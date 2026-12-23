"""Importe le catalogue PMB (dump local) vers les modèles de `catalogue`.

Deux phases : extraction en flux vers des fichiers JSON temporaires, puis
chargement par lots dans l'ordre des dépendances. Simulation par défaut
(`--apply` pour écrire). La sortie ne contient que des compteurs : jamais de
titre, nom, code-barres ni valeur personnelle.
"""
import base64
import binascii
import hashlib
import io
import json
import re
import shutil
import tempfile
from collections import Counter
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlparse

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone
from PIL import Image, UnidentifiedImageError

from catalogue import parsing
from catalogue.models import (
    Auteur,
    Bulletin,
    Categorie,
    CodeStat,
    Collection,
    Editeur,
    Exemplaire,
    Notice,
    NoticeCategorie,
    Responsabilite,
    Section,
    Serie,
    Site,
    SousCollection,
    StatutExemplaire,
    TypeDocument,
)

LOT = 1000
TAILLE_MAX_INSTRUCTION = 16_000_000
MAX_REJETS = 1000
TAILLE_MAX_COUVERTURE = 2 * 1024 * 1024
LONGUEUR_MAX_URL_COUVERTURE = 1000
DATA_IMAGE_RE = re.compile(
    r"^data:image/(?P<format>[a-zA-Z0-9.+-]+);base64,(?P<donnees>.+)$",
    re.DOTALL,
)
FORMATS_COUVERTURE = {
    "GIF": "gif",
    "JPEG": "jpg",
    "PNG": "png",
    "WEBP": "webp",
}

COLONNES = {
    "docs_location": ["idlocation", "location_libelle", "location_visible_opac"],
    "docs_section": ["idsection", "section_libelle", "section_libelle_opac"],
    "docs_statut": [
        "idstatut", "statut_libelle", "statut_libelle_opac", "pret_flag",
        "transfert_flag", "statut_allow_resa",
    ],
    "docs_type": [
        "idtyp_doc", "tdoc_libelle", "duree_pret", "duree_resa", "tarif_pret",
        "tdoc_codage_import",
    ],
    "docs_codestat": ["idcode", "codestat_libelle"],
    "publishers": ["ed_id", "ed_name", "ed_web", "ed_comment"],
    "collections": [
        "collection_id", "collection_name", "collection_parent",
        "collection_issn", "collection_web", "collection_comment",
    ],
    "sub_collections": [
        "sub_coll_id", "sub_coll_name", "sub_coll_parent", "sub_coll_issn",
        "subcollection_web", "subcollection_comment",
    ],
    "series": ["serie_id", "serie_name"],
    "categories": ["num_noeud", "num_thesaurus", "langue", "libelle_categorie"],
    "authors": [
        "author_id", "author_type", "author_name", "author_rejete", "author_date",
        "author_see", "author_web", "author_comment", "author_lieu", "author_ville",
        "author_pays", "author_subdivision", "author_numero", "author_isni",
    ],
    "notices": [
        "notice_id", "typdoc", "tit1", "tit2", "tit3", "tit4", "tparent_id",
        "tnvol", "ed1_id", "ed2_id", "coll_id", "subcoll_id", "year", "nocoll",
        "mention_edition", "code", "npages", "ill", "size", "accomp", "n_gen",
        "n_contenu", "n_resume", "lien", "eformat", "niveau_biblio",
        "niveau_hierar", "statut", "commentaire_gestion", "prix", "create_date",
        "update_date", "signature", "thumbnail_url", "date_parution",
        "indexation_lang",
    ],
    "bulletins": [
        "bulletin_id", "bulletin_numero", "bulletin_notice", "mention_date",
        "date_date", "bulletin_titre", "bulletin_cb", "num_notice",
    ],
    "exemplaires": [
        "expl_id", "expl_cb", "expl_notice", "expl_bulletin", "expl_typdoc",
        "expl_cote", "expl_section", "expl_statut", "expl_location",
        "expl_codestat", "expl_date_depot", "expl_date_retour", "expl_note",
        "expl_prix", "expl_lastempr", "last_loan_date", "create_date",
        "update_date", "expl_comment", "expl_nbparts",
    ],
    "responsability": [
        "id_responsability", "responsability_author", "responsability_notice",
        "responsability_fonction", "responsability_type", "responsability_ordre",
    ],
    "notices_categories": [
        "notcateg_notice", "num_noeud", "num_vedette", "ordre_vedette",
        "ordre_categorie",
    ],
}

ORDRE = [
    "docs_location", "docs_section", "docs_statut", "docs_type",
    "docs_codestat", "publishers", "collections", "sub_collections", "series",
    "categories", "authors", "notices", "bulletins", "exemplaires",
    "responsability", "notices_categories",
]


def _int(valeur, defaut=0):
    if valeur is None or valeur == "":
        return defaut
    try:
        return int(valeur)
    except (TypeError, ValueError):
        return defaut


def _texte(valeur, defaut=""):
    return defaut if valeur is None else str(valeur)


def _date(valeur):
    if not valeur or str(valeur).startswith("0000"):
        return None
    try:
        return datetime.strptime(str(valeur)[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def _horodatage(valeur):
    if not valeur or str(valeur).startswith("0000"):
        return None
    for format_ in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            naive = datetime.strptime(str(valeur)[:19], format_)
        except ValueError:
            continue
        return timezone.make_aware(naive, UTC)
    return None


def _code_barres(valeur):
    texte = _texte(valeur).strip()
    return texte or None


def _decimal(valeur):
    try:
        return Decimal(_texte(valeur) or "0")
    except InvalidOperation:
        return Decimal("0")


def _url_couverture_externe(valeur) -> str | None:
    """Retourne une URL http(s) valide et de longueur raisonnable."""
    texte = _texte(valeur).strip()
    if not texte or len(texte) > LONGUEUR_MAX_URL_COUVERTURE:
        return None
    analyse = urlparse(texte)
    if analyse.scheme.lower() not in ("http", "https") or not analyse.netloc:
        return None
    return texte


def _url_pmb_couverture(url: str) -> bool:
    """Vrai pour les images servies par PMB (cache ou getimage.php)."""
    analyse = urlparse(url)
    hote = analyse.netloc.lower()
    chemin = analyse.path.lower()
    return (
        hote.endswith("reseaubibli.fr")
        or hote.endswith("pmbpro.net")
        or "/img_cache/" in chemin
        or chemin.endswith("/getimage.php")
    )


def _decoder_couverture_data_uri(valeur) -> tuple[bytes, str] | None:
    """Décode et valide une image embarquée ``data:image/...;base64``."""
    texte = _texte(valeur).strip()
    correspondance = DATA_IMAGE_RE.match(texte)
    if correspondance is None:
        return None
    type_mime = correspondance.group("format").lower()
    if type_mime not in ("gif", "jpeg", "jpg", "png", "webp"):
        return None
    donnees = "".join(correspondance.group("donnees").split())
    if len(donnees) > TAILLE_MAX_COUVERTURE * 2:
        return None
    try:
        brut = base64.b64decode(donnees, validate=True)
    except (binascii.Error, ValueError):
        return None
    if not brut or len(brut) > TAILLE_MAX_COUVERTURE:
        return None
    try:
        with Image.open(io.BytesIO(brut)) as image:
            image.load()
            format_image = (image.format or "").upper()
            if image.width <= 0 or image.height <= 0:
                return None
    except (UnidentifiedImageError, OSError, ValueError):
        return None
    extension = FORMATS_COUVERTURE.get(format_image)
    if extension is None:
        return None
    return brut, extension


def extraire(
    chemin: Path,
    dossier: Path,
    limite=None,
    taille_max=TAILLE_MAX_INSTRUCTION,
):
    """Lit le dump en flux et écrit une ligne JSON par enregistrement cible."""
    colonnes = {}
    fichiers = {}
    compteurs = Counter()
    rejets = []

    def sortie(table):
        if table not in fichiers:
            fichiers[table] = (dossier / f"{table}.jsonl").open("w", encoding="utf-8")
        return fichiers[table]

    def rejeter(table, motif, ligne=None):
        compteurs["rejets"] += 1
        if len(rejets) >= MAX_REJETS:
            return
        rejet = {"table": table, "motif": motif}
        if ligne is not None:
            rejet["ligne"] = ligne
        rejets.append(rejet)

    def traiter(texte, ligne):
        m = parsing.CREATE_RE.match(texte)
        if m and m.group(1) in COLONNES:
            colonnes[m.group(1)] = parsing.colonnes_create(texte)
            return

        debut = parsing.INSERT_DEBUT_RE.match(texte)
        table = debut.group(1) if debut else "?"
        m = parsing.INSERT_RE.match(texte)
        if not m:
            rejeter(table, "INSERT illisible", ligne)
            return
        explicites = (
            parsing.colonnes_insert(m.group("colonnes"))
            if m.group("colonnes")
            else None
        )
        noms = explicites or colonnes.get(table)
        if not noms:
            rejeter(table, "CREATE TABLE absent", ligne)
            return
        index = {nom: i for i, nom in enumerate(noms)}
        voulues = [colonne for colonne in COLONNES[table] if colonne in index]
        try:
            for morceau in parsing.iter_tuples(texte[m.end():]):
                if limite is not None and compteurs[table] >= limite:
                    break
                try:
                    valeurs = parsing.decouper_valeurs(morceau)
                except ValueError:
                    rejeter(table, "tuple mal formé", ligne)
                    continue
                if len(valeurs) != len(noms):
                    rejeter(table, "nombre de colonnes inattendu", ligne)
                    continue
                sortie(table).write(
                    json.dumps(
                        {c: valeurs[index[c]] for c in voulues},
                        ensure_ascii=False,
                    )
                    + "\n"
                )
                compteurs[table] += 1
        except ValueError:
            rejeter(table, "tuple mal formé", ligne)

    def interesser(ligne):
        m = parsing.CREATE_RE.match(ligne)
        if m:
            return m.group(1) in COLONNES
        m = parsing.INSERT_DEBUT_RE.match(ligne)
        return bool(m and m.group(1) in COLONNES)

    try:
        with open(chemin, "rb") as flux:
            try:
                for texte, complet, ligne in parsing.iter_instructions(
                    flux, taille_max, interesser=interesser
                ):
                    if not complet:
                        m = parsing.CREATE_RE.match(texte) or (
                            parsing.INSERT_DEBUT_RE.match(texte)
                        )
                        if m and m.group(1) in COLONNES:
                            rejeter(m.group(1), "instruction non terminée", ligne)
                        continue
                    m = parsing.CREATE_RE.match(texte)
                    if m and m.group(1) in COLONNES:
                        traiter(texte, ligne)
                        continue
                    m = parsing.INSERT_DEBUT_RE.match(texte)
                    if m and m.group(1) in COLONNES:
                        traiter(texte, ligne)
            except ValueError as exc:
                raise CommandError(f"dump SQL invalide : {exc}") from exc
    finally:
        for fichier in fichiers.values():
            fichier.close()
    return compteurs, rejets


def _lignes(dossier: Path, table: str):
    chemin = dossier / f"{table}.jsonl"
    if not chemin.exists():
        return
    with chemin.open(encoding="utf-8") as fichier:
        for ligne in fichier:
            yield json.loads(ligne)


class Chargeur:
    """Charge les JSON extraits dans les modèles, dans l'ordre des dépendances."""

    def __init__(self, dossier: Path):
        self.dossier = dossier
        self.compteurs = {
            table: Counter(lus=0, crees=0, existants=0, mis_a_jour=0, rejets=0)
            for table in ORDRE
        }
        self.references_manquantes = 0
        self.references_par_table = Counter()
        self.motifs = []
        self.maps = {}
        self.couvertures = Counter(
            fichiers=0, urls=0, ignorees=0, pmb_differees=0
        )
        self.couvertures_existantes = dict(
            Notice.objects.exclude(couverture__in=["", None]).values_list(
                "legacy_notice_id", "couverture"
            )
        )
        self.stockage_couvertures = Notice._meta.get_field("couverture").storage
        self.notices_protegees = set()

    def _mettre_a_jour(self, modele, lot, champs):
        if not lot:
            return
        noms = [modele._meta.get_field(nom).name for nom in champs]
        # Chaque ligne du CASE SQLite consomme deux paramètres (clé + valeur)
        # par champ, plus la clé du WHERE. On borne le lot pour rester sous
        # la limite de variables SQL de SQLite.
        max_variables = connection.features.max_query_params or 999
        par_objet = max(1, 2 * len(noms) + 1)
        taille_lot = max(1, min(LOT, max_variables // par_objet))
        with transaction.atomic():
            modele.objects.bulk_update(lot, noms, batch_size=taille_lot)

    def _charger(
        self, modele, table, cle_modele, cle_source, construire,
        preserver_si=None,
    ):
        compteur = self.compteurs[table]
        existants = dict(modele.objects.values_list(cle_modele, "pk"))
        protegees = set()
        if preserver_si:
            protegees = set(
                modele.objects.filter(**{preserver_si: True}).values_list(
                    cle_modele, flat=True
                )
            )
        lot = []
        lot_maj = []
        champs_maj = None
        for ligne in _lignes(self.dossier, table):
            compteur["lus"] += 1
            legacy = _int(ligne.get(cle_source), None)
            if legacy is None:
                compteur["rejets"] += 1
                self.motifs.append({"table": table, "motif": "identifiant invalide"})
                continue
            if legacy in existants:
                compteur["existants"] += 1
                if legacy in protegees:
                    self.notices_protegees.add(existants[legacy])
                    continue
                if existants[legacy] is None:
                    continue
            donnees = construire(ligne)
            if legacy in existants:
                if champs_maj is None:
                    champs_maj = list(donnees)
                lot_maj.append(
                    modele(pk=existants[legacy], **donnees)
                )
                if len(lot_maj) >= LOT:
                    self._mettre_a_jour(modele, lot_maj, champs_maj)
                    compteur["mis_a_jour"] += len(lot_maj)
                    lot_maj.clear()
                continue
            lot.append(modele(**{cle_modele: legacy}, **donnees))
            existants[legacy] = None
            if len(lot) >= LOT:
                self._inserer(modele, lot)
                compteur["crees"] += len(lot)
                lot.clear()
        if lot:
            self._inserer(modele, lot)
            compteur["crees"] += len(lot)
        if lot_maj:
            self._mettre_a_jour(modele, lot_maj, champs_maj)
            compteur["mis_a_jour"] += len(lot_maj)

    @staticmethod
    def _inserer(modele, lot):
        with transaction.atomic():
            modele.objects.bulk_create(lot)

    def _charger_categories(self):
        compteur = self.compteurs["categories"]
        existants = {
            (noeud, langue): pk
            for noeud, langue, pk in Categorie.objects.values_list(
                "legacy_num_noeud", "langue", "pk"
            )
        }
        lot = []
        lot_maj = []
        for ligne in _lignes(self.dossier, "categories"):
            compteur["lus"] += 1
            noeud = _int(ligne.get("num_noeud"), None)
            langue = _texte(ligne.get("langue"), "fr_FR") or "fr_FR"
            if noeud is None:
                compteur["rejets"] += 1
                continue
            cle = (noeud, langue)
            donnees = {
                "legacy_num_thesaurus": _int(ligne.get("num_thesaurus"), 1),
                "libelle": _texte(ligne.get("libelle_categorie")),
            }
            if cle in existants:
                compteur["existants"] += 1
                if existants[cle] is None:
                    continue
                lot_maj.append(Categorie(pk=existants[cle], **donnees))
                if len(lot_maj) >= LOT:
                    self._mettre_a_jour(
                        Categorie,
                        lot_maj,
                        ["legacy_num_thesaurus", "libelle"],
                    )
                    compteur["mis_a_jour"] += len(lot_maj)
                    lot_maj.clear()
                continue
            lot.append(
                Categorie(
                    legacy_num_noeud=noeud,
                    langue=langue,
                    **donnees,
                )
            )
            existants[cle] = None
            if len(lot) >= LOT:
                self._inserer(Categorie, lot)
                compteur["crees"] += len(lot)
                lot.clear()
        if lot:
            self._inserer(Categorie, lot)
            compteur["crees"] += len(lot)
        if lot_maj:
            self._mettre_a_jour(
                Categorie,
                lot_maj,
                ["legacy_num_thesaurus", "libelle"],
            )
            compteur["mis_a_jour"] += len(lot_maj)

    def _maj_auto_reference(
        self, modele, table, cle_source, cle_propre, cle_modele, champ, cible, cle_cible,
        exclure=None,
    ):
        ids_cible = dict(cible.objects.values_list(cle_cible, "pk"))
        ids_propres = dict(modele.objects.values_list(cle_modele, "pk"))
        exclure = exclure or set()
        lot = []
        for ligne in _lignes(self.dossier, table):
            parent = _int(ligne.get(cle_source))
            if not parent:
                continue
            propre = _int(ligne.get(cle_propre), None)
            if propre not in ids_propres:
                continue
            if ids_propres[propre] in exclure:
                continue
            if parent not in ids_cible:
                self.references_manquantes += 1
                self.references_par_table[table] += 1
                continue
            lot.append(modele(pk=ids_propres[propre], **{f"{champ}_id": ids_cible[parent]}))
            if len(lot) >= LOT:
                modele.objects.bulk_update(lot, [champ], batch_size=LOT)
                lot.clear()
        if lot:
            modele.objects.bulk_update(lot, [champ], batch_size=LOT)

    def _charger_responsabilites(self):
        compteur = self.compteurs["responsability"]
        notices, auteurs = self.maps["notice"], self.maps["auteur"]
        existants = set(
            Responsabilite.objects.values_list("notice_id", "auteur_id", "fonction", "ordre")
        )
        lot = []
        for ligne in _lignes(self.dossier, "responsability"):
            compteur["lus"] += 1
            notice = notices.get(_int(ligne.get("responsability_notice")))
            auteur = auteurs.get(_int(ligne.get("responsability_author")))
            if not notice or not auteur:
                compteur["rejets"] += 1
                self.references_manquantes += 1
                self.references_par_table["responsability"] += 1
                continue
            fonction = _texte(ligne.get("responsability_fonction"))
            ordre = _int(ligne.get("responsability_ordre"))
            cle = (notice, auteur, fonction, ordre)
            if cle in existants:
                compteur["existants"] += 1
                continue
            lot.append(
                Responsabilite(
                    notice_id=notice,
                    auteur_id=auteur,
                    fonction=fonction,
                    type_lien=_int(ligne.get("responsability_type")),
                    ordre=ordre,
                )
            )
            existants.add(cle)
            if len(lot) >= LOT:
                self._inserer(Responsabilite, lot)
                compteur["crees"] += len(lot)
                lot.clear()
        if lot:
            self._inserer(Responsabilite, lot)
            compteur["crees"] += len(lot)

    def _charger_notices_categories(self):
        compteur = self.compteurs["notices_categories"]
        notices, categories = self.maps["notice"], self.maps["categorie"]
        existants = set(
            NoticeCategorie.objects.values_list("notice_id", "categorie_id", "num_vedette")
        )
        lot = []
        for ligne in _lignes(self.dossier, "notices_categories"):
            compteur["lus"] += 1
            notice = notices.get(_int(ligne.get("notcateg_notice")))
            categorie = categories.get(_int(ligne.get("num_noeud")))
            if not notice or not categorie:
                compteur["rejets"] += 1
                self.references_manquantes += 1
                self.references_par_table["notices_categories"] += 1
                continue
            vedette = _int(ligne.get("num_vedette"))
            cle = (notice, categorie, vedette)
            if cle in existants:
                compteur["existants"] += 1
                continue
            lot.append(
                NoticeCategorie(
                    notice_id=notice,
                    categorie_id=categorie,
                    num_vedette=vedette,
                    ordre_vedette=_int(ligne.get("ordre_vedette"), 1),
                    ordre_categorie=_int(ligne.get("ordre_categorie")),
                )
            )
            existants.add(cle)
            if len(lot) >= LOT:
                self._inserer(NoticeCategorie, lot)
                compteur["crees"] += len(lot)
                lot.clear()
        if lot:
            self._inserer(NoticeCategorie, lot)
            compteur["crees"] += len(lot)

    def charger(self):
        self._charger(
            Site, "docs_location", "legacy_idlocation", "idlocation",
            lambda ligne: {
                "libelle": _texte(ligne.get("location_libelle")),
                "visible_opac": bool(_int(ligne.get("location_visible_opac"), 1)),
            },
        )
        self._charger(
            Section, "docs_section", "legacy_idsection", "idsection",
            lambda ligne: {
                "libelle": _texte(ligne.get("section_libelle")),
                "libelle_opac": _texte(ligne.get("section_libelle_opac")),
            },
        )
        self._charger(
            StatutExemplaire, "docs_statut", "legacy_idstatut", "idstatut",
            lambda ligne: {
                "libelle": _texte(ligne.get("statut_libelle")),
                "libelle_opac": _texte(ligne.get("statut_libelle_opac")),
                "pret_flag": _int(ligne.get("pret_flag"), 1),
                "transfert_flag": _int(ligne.get("transfert_flag"), 1),
                "allow_resa": bool(_int(ligne.get("statut_allow_resa"))),
            },
        )
        self._charger(
            TypeDocument, "docs_type", "legacy_idtyp_doc", "idtyp_doc",
            lambda ligne: {
                "libelle": _texte(ligne.get("tdoc_libelle")),
                "duree_pret": _int(ligne.get("duree_pret"), 31),
                "duree_resa": _int(ligne.get("duree_resa"), 15),
                "tarif_pret": _decimal(ligne.get("tarif_pret")),
                "codage_import": _texte(ligne.get("tdoc_codage_import")),
            },
        )
        self._charger(
            CodeStat, "docs_codestat", "legacy_idcode", "idcode",
            lambda ligne: {"libelle": _texte(ligne.get("codestat_libelle"))},
        )
        self._charger(
            Editeur, "publishers", "legacy_ed_id", "ed_id",
            lambda ligne: {
                "nom": _texte(ligne.get("ed_name")),
                "site_web": _texte(ligne.get("ed_web")),
                "commentaire": _texte(ligne.get("ed_comment")),
            },
        )
        self._charger(
            Collection, "collections", "legacy_collection_id", "collection_id",
            lambda ligne: {
                "nom": _texte(ligne.get("collection_name")),
                "issn": _texte(ligne.get("collection_issn")),
            },
        )
        self._charger(
            SousCollection, "sub_collections", "legacy_sub_coll_id", "sub_coll_id",
            lambda ligne: {
                "nom": _texte(ligne.get("sub_coll_name")),
                "issn": _texte(ligne.get("sub_coll_issn")),
            },
        )
        self._charger(
            Serie, "series", "legacy_serie_id", "serie_id",
            lambda ligne: {"nom": _texte(ligne.get("serie_name"))},
        )
        self._charger_categories()
        self._charger(
            Auteur, "authors", "legacy_author_id", "author_id",
            lambda ligne: {
                "type_auteur": _texte(ligne.get("author_type")),
                "nom": _texte(ligne.get("author_name")),
                "nom_rejete": _texte(ligne.get("author_rejete")),
                "date": _texte(ligne.get("author_date")),
                "web": _texte(ligne.get("author_web")),
                "commentaire": _texte(ligne.get("author_comment")),
                "lieu": _texte(ligne.get("author_lieu")),
                "ville": _texte(ligne.get("author_ville")),
                "pays": _texte(ligne.get("author_pays")),
                "subdivision": _texte(ligne.get("author_subdivision")),
                "numero": _texte(ligne.get("author_numero")),
                "isni": _texte(ligne.get("author_isni")),
            },
        )

        self._maj_auto_reference(
            Collection, "collections", "collection_parent", "collection_id",
            "legacy_collection_id", "editeur", Editeur, "legacy_ed_id",
        )
        self._maj_auto_reference(
            SousCollection, "sub_collections", "sub_coll_parent", "sub_coll_id",
            "legacy_sub_coll_id", "parent", Collection, "legacy_collection_id",
        )
        self._maj_auto_reference(
            Auteur, "authors", "author_see", "author_id",
            "legacy_author_id", "see", Auteur, "legacy_author_id",
        )

        self.maps = {
            "editeur": dict(Editeur.objects.values_list("legacy_ed_id", "pk")),
            "collection": dict(Collection.objects.values_list("legacy_collection_id", "pk")),
            "sous_collection": dict(
                SousCollection.objects.values_list("legacy_sub_coll_id", "pk")
            ),
        }
        self._charger(
            Notice, "notices", "legacy_notice_id", "notice_id", self._notice,
            preserver_si="modifie_manuellement",
        )

        self._maj_auto_reference(
            Notice, "notices", "tparent_id", "notice_id",
            "legacy_notice_id", "serie", Serie, "legacy_serie_id",
            exclure=self.notices_protegees,
        )

        self.maps["notice"] = dict(Notice.objects.values_list("legacy_notice_id", "pk"))
        self.maps["categorie"] = {}
        for noeud, _langue, pk in Categorie.objects.order_by(
            "legacy_num_noeud", "langue"
        ).values_list("legacy_num_noeud", "langue", "pk"):
            self.maps["categorie"].setdefault(noeud, pk)

        self._charger(Bulletin, "bulletins", "legacy_bulletin_id", "bulletin_id", self._bulletin)
        self.maps["bulletin"] = dict(
            Bulletin.objects.values_list("legacy_bulletin_id", "pk")
        )
        self._charger(
            Exemplaire, "exemplaires", "legacy_expl_id", "expl_id", self._exemplaire
        )
        self.maps["auteur"] = dict(Auteur.objects.values_list("legacy_author_id", "pk"))
        self._charger_responsabilites()
        self._charger_notices_categories()

    def _couverture_notice(self, ligne) -> tuple[str, str]:
        """Classe ``thumbnail_url`` : fichier local, URL externe ou ignoré."""
        legacy = _int(ligne.get("notice_id"), None)
        valeur = _texte(ligne.get("thumbnail_url")).strip()
        nouveau_fichier = ""
        nouvelle_url = ""
        ancien_fichier = (
            self.couvertures_existantes.get(legacy, "") if legacy is not None else ""
        )
        if valeur:
            if valeur.lower().startswith("data:"):
                decode = _decoder_couverture_data_uri(valeur)
                if decode is None:
                    self.couvertures["ignorees"] += 1
                else:
                    brut, extension = decode
                    empreinte = hashlib.sha1(brut).hexdigest()[:12]
                    nom = f"catalogue/couvertures/{legacy}-{empreinte}.{extension}"
                    if self.stockage_couvertures.exists(nom):
                        nouveau_fichier = nom
                    else:
                        try:
                            nouveau_fichier = self.stockage_couvertures.save(
                                nom, ContentFile(brut)
                            )
                        except OSError:
                            self.couvertures["ignorees"] += 1
                    if nouveau_fichier:
                        self.couvertures["fichiers"] += 1
            else:
                url = _url_couverture_externe(valeur)
                if url is None:
                    self.couvertures["ignorees"] += 1
                elif _url_pmb_couverture(url):
                    self.couvertures["pmb_differees"] += 1
                else:
                    nouvelle_url = url
                    self.couvertures["urls"] += 1
        if (
            ancien_fichier
            and ancien_fichier != nouveau_fichier
            and ancien_fichier.startswith("catalogue/couvertures/")
        ):
            try:
                self.stockage_couvertures.delete(ancien_fichier)
            except OSError:
                pass
        if legacy is not None:
            self.couvertures_existantes[legacy] = nouveau_fichier
        return nouveau_fichier, nouvelle_url

    def _notice(self, ligne):
        editeurs, collections = self.maps["editeur"], self.maps["collection"]
        sous_collections = self.maps["sous_collection"]
        couverture, couverture_url = self._couverture_notice(ligne)

        def fk(carte, valeur):
            identifiant = _int(valeur)
            if identifiant and identifiant not in carte:
                self.references_manquantes += 1
                self.references_par_table["notices"] += 1
                return None
            return carte.get(identifiant)

        return {
            "typdoc": _texte(ligne.get("typdoc")),
            "titre": _texte(ligne.get("tit1")),
            "titre_complement": _texte(ligne.get("tit2")),
            "titre_complement_2": _texte(ligne.get("tit3")),
            "titre_complement_3": _texte(ligne.get("tit4")),
            "numero_volume": _texte(ligne.get("tnvol")),
            "editeur_1_id": fk(editeurs, ligne.get("ed1_id")),
            "editeur_2_id": fk(editeurs, ligne.get("ed2_id")),
            "collection_id": fk(collections, ligne.get("coll_id")),
            "sous_collection_id": fk(sous_collections, ligne.get("subcoll_id")),
            "annee": _texte(ligne.get("year")),
            "mention_collection": _texte(ligne.get("nocoll")),
            "mention_edition": _texte(ligne.get("mention_edition")),
            "code": _texte(ligne.get("code")),
            "nb_pages": _texte(ligne.get("npages")),
            "illustration": _texte(ligne.get("ill")),
            "dimensions": _texte(ligne.get("size")),
            "accompagnement": _texte(ligne.get("accomp")),
            "notes_generales": _texte(ligne.get("n_gen")),
            "notes_contenu": _texte(ligne.get("n_contenu")),
            "resume": _texte(ligne.get("n_resume")),
            "lien": _texte(ligne.get("lien")),
            "format_electronique": _texte(ligne.get("eformat")),
            "niveau_biblio": _texte(ligne.get("niveau_biblio"), "m") or "m",
            "niveau_hierar": _texte(ligne.get("niveau_hierar"), "0") or "0",
            "statut": _int(ligne.get("statut"), 1),
            "commentaire_gestion": _texte(ligne.get("commentaire_gestion")),
            "prix": _texte(ligne.get("prix")),
            "date_parution": _date(ligne.get("date_parution")),
            "cree_le": _horodatage(ligne.get("create_date")),
            "modifie_le": _horodatage(ligne.get("update_date")),
            "signature": _texte(ligne.get("signature")),
            "langue_indexation": _texte(ligne.get("indexation_lang")),
            "couverture": couverture,
            "couverture_url": couverture_url,
        }

    def _bulletin(self, ligne):
        notices = self.maps["notice"]

        def fk(valeur):
            identifiant = _int(valeur)
            if identifiant and identifiant not in notices:
                self.references_manquantes += 1
                self.references_par_table["bulletins"] += 1
                return None
            return notices.get(identifiant)

        return {
            "numero": _texte(ligne.get("bulletin_numero")),
            "notice_id": fk(ligne.get("bulletin_notice")),
            "notice_depouillement_id": fk(ligne.get("num_notice")),
            "mention_date": _texte(ligne.get("mention_date")),
            "date": _date(ligne.get("date_date")),
            "titre": _texte(ligne.get("bulletin_titre")),
            "code_barres": _code_barres(ligne.get("bulletin_cb")),
        }

    def _exemplaire(self, ligne):
        notices = self.maps["notice"]
        bulletins = self.maps["bulletin"]

        def fk(carte, valeur):
            identifiant = _int(valeur)
            if identifiant and identifiant not in carte:
                self.references_manquantes += 1
                self.references_par_table["exemplaires"] += 1
                return None
            return carte.get(identifiant)

        return {
            "code_barres": _code_barres(ligne.get("expl_cb")),
            "notice_id": fk(notices, ligne.get("expl_notice")),
            "bulletin_id": fk(bulletins, ligne.get("expl_bulletin")),
            "type_document_id": fk(self._ids(TypeDocument, "legacy_idtyp_doc"), ligne.get("expl_typdoc")),
            "cote": _texte(ligne.get("expl_cote")),
            "section_id": fk(self._ids(Section, "legacy_idsection"), ligne.get("expl_section")),
            "statut_id": fk(self._ids(StatutExemplaire, "legacy_idstatut"), ligne.get("expl_statut")),
            "site_id": fk(self._ids(Site, "legacy_idlocation"), ligne.get("expl_location")),
            "code_stat_id": fk(self._ids(CodeStat, "legacy_idcode"), ligne.get("expl_codestat")),
            "date_depot": _date(ligne.get("expl_date_depot")),
            "date_retour": _date(ligne.get("expl_date_retour")),
            "note": _texte(ligne.get("expl_note")),
            "prix": _texte(ligne.get("expl_prix")),
            "commentaire": _texte(ligne.get("expl_comment")),
            "nb_parts": _int(ligne.get("expl_nbparts"), 1),
            "last_empr_legacy": _int(ligne.get("expl_lastempr")),
            "dernier_pret": _date(ligne.get("last_loan_date")),
            "cree_le": _horodatage(ligne.get("create_date")),
            "modifie_le": _horodatage(ligne.get("update_date")),
        }

    def _ids(self, modele, champ):
        cle = f"ids_{modele.__name__}"
        if cle not in self.maps:
            self.maps[cle] = dict(modele.objects.values_list(champ, "pk"))
        return self.maps[cle]

    def rapport(self):
        lignes = []
        for table in ORDRE:
            c = self.compteurs[table]
            lignes.append(
                f"{table}: lus={c['lus']} crees={c['crees']} "
                f"existants={c['existants']} mis_a_jour={c['mis_a_jour']} "
                f"rejets={c['rejets']}"
            )
        c = self.couvertures
        lignes.append(
            f"couvertures: fichiers={c['fichiers']} urls={c['urls']} "
            f"ignorees={c['ignorees']} pmb_differees={c['pmb_differees']}"
        )
        lignes.append(
            f"notices_protegees={len(self.notices_protegees)}"
        )
        return "\n".join(lignes)


class Command(BaseCommand):
    help = (
        "Importe le catalogue PMB (dump SQL local) : simulation par défaut, "
        "--apply pour écrire."
    )

    def add_arguments(self, parser):
        parser.add_argument("--source", required=True, help="Chemin du dump PMB (.sql, local).")
        parser.add_argument("--apply", action="store_true", help="Écrit en base (défaut : simulation).")
        parser.add_argument("--rejets", default=None, help="Fichier JSON local des rejets (sans valeurs).")
        parser.add_argument("--limite", type=int, default=None, help="Nombre maximum de lignes par table.")
        parser.add_argument(
            "--garder-extraction", action="store_true",
            help="Conserve le dossier temporaire d'extraction.",
        )

    def handle(self, *args, **options):
        chemin = Path(options["source"])
        if not chemin.is_file():
            raise CommandError(f"source introuvable : {chemin}")
        if options["limite"] is not None and options["limite"] < 1:
            raise CommandError("--limite doit être supérieur à zéro")

        dossier = Path(tempfile.mkdtemp(prefix="pmb-catalogue-"))
        try:
            compteurs, rejets = extraire(chemin, dossier, options["limite"])
            resume = " ".join(f"{table}={compteurs.get(table, 0)}" for table in ORDRE)
            self.stdout.write(
                f"extraction: {resume} rejets={compteurs.get('rejets', 0)}"
            )
            if options["apply"]:
                chargeur = Chargeur(dossier)
                chargeur.charger()
                self.stdout.write(chargeur.rapport())
                self.stdout.write(
                    f"references_manquantes={chargeur.references_manquantes} "
                    f"detail={dict(sorted(chargeur.references_par_table.items()))} "
                    f"mode=apply"
                )
                rejets.extend(chargeur.motifs)
            else:
                self.stdout.write("mode=dry-run : aucune ecriture")
            if options["rejets"]:
                Path(options["rejets"]).write_text(
                    json.dumps(rejets, ensure_ascii=False, indent=1), encoding="utf-8"
                )
                self.stdout.write(
                    f"rejets detailles dans {options['rejets']} (local, a ne pas committer)"
                )
        finally:
            if options["garder_extraction"]:
                self.stdout.write(f"extraction conservee dans {dossier}")
            else:
                shutil.rmtree(dossier, ignore_errors=True)
