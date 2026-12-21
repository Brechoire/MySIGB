"""Importe les adhérents PMB (dump local) vers les modèles de `adherents`.

Deux phases : extraction en flux vers des fichiers JSON temporaires, puis
chargement par lots dans l'ordre des dépendances. Simulation par défaut
(`--apply` pour écrire). La sortie et le journal de rejets ne contiennent que
des compteurs et des identifiants techniques : jamais de nom, de coordonnée
ni de secret.

Colonnes volontairement exclues de l'extraction :
``empr_password``, ``empr_password_is_encrypted``, ``empr_digest``,
``cle_validation``, ``empr_pnb_password``, ``empr_pnb_password_hint``,
``mfa_secret_code``, ``mfa_favorite`` et ``empr_ldap``.
"""
import json
import re
import shutil
import tempfile
from collections import Counter
from datetime import UTC, date, datetime
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone

from adherents.models import (
    AccesOpac,
    Adherent,
    AdhesionGroupe,
    CategorieAdherent,
    CodeStatAdherent,
    GroupeAdherent,
    StatutAdherent,
)
from catalogue import parsing
from catalogue.models import Site

LOT = 1000
TAILLE_MAX_INSTRUCTION = 16_000_000
MAX_REJETS = 1000

COLONNES = {
    "empr_categ": [
        "id_categ_empr", "libelle", "duree_adhesion", "age_min", "age_max",
    ],
    "empr_codestat": ["idcode", "libelle"],
    "empr_statut": ["idstatut", "statut_libelle", "allow_loan"],
    "groupe": ["id_groupe", "libelle_groupe"],
    "empr": [
        "id_empr", "empr_cb", "empr_nom", "empr_prenom", "empr_adr1",
        "empr_adr2", "empr_cp", "empr_ville", "empr_pays", "empr_mail",
        "empr_tel1", "empr_tel2", "empr_prof", "empr_year", "empr_categ",
        "empr_codestat", "empr_creation", "empr_modif", "empr_sexe",
        "empr_date_adhesion", "empr_date_expiration", "empr_msg", "empr_lang",
        "last_loan_date", "empr_location", "date_fin_blocage", "total_loans",
        "empr_statut", "empr_login", "empr_sms",
    ],
    "empr_custom": ["idchamp", "name"],
    "empr_custom_values": [
        "empr_custom_champ", "empr_custom_origine", "empr_custom_small_text",
        "empr_custom_integer", "empr_custom_date",
    ],
    "empr_groupe": ["empr_id", "groupe_id"],
}

ORDRE = [
    "empr_categ", "empr_codestat", "empr_statut", "groupe", "empr",
    "empr_groupe",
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


def _naissance(valeur, annee):
    """Ne pas inventer le siècle d'une date courte ni le jour d'une année seule."""
    texte = _texte(valeur).strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", texte):
        return _date(texte)
    m = re.fullmatch(r"(\d{1,2})[ ./-](\d{1,2})[ ./-](\d{2}|\d{4})", texte)
    if not m:
        return None
    jour, mois, an = m.groups()
    if len(an) == 2:
        if annee < 1000 or annee % 100 != int(an):
            return None
        an = str(annee)
    try:
        return date(int(an), int(mois), int(jour))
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


def _langue(valeur):
    texte = _texte(valeur).strip().replace("-", "_")
    return texte.split("_")[0][:10] or "fr"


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
                if limite is not None and table in ORDRE and compteurs[table] >= limite:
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


CHAMPS_PERSO = {
    "cp_ancien_num": "ancien_numero",
    "cp_date_naissance": "date_naissance",
    "cp_lieu_naissance": "lieu_naissance",
    "departement_naissance": "departement_naissance",
    "cp_mailing": "mailing_animations",
    "cp_portage_dom": "portage_domicile",
}


def _complements(dossier, lecteurs):
    champs = {
        _int(ligne.get("idchamp")): CHAMPS_PERSO[ligne["name"]]
        for ligne in _lignes(dossier, "empr_custom") if ligne.get("name") in CHAMPS_PERSO
    }
    for ligne in _lignes(dossier, "empr_custom_values"):
        lecteur = lecteurs.get(_int(ligne.get("empr_custom_origine")))
        champ = champs.get(_int(ligne.get("empr_custom_champ")))
        if lecteur is None or not champ:
            continue
        valeur = _texte(ligne.get("empr_custom_small_text")).strip()
        if champ == "mailing_animations":
            valeur = {1: True, 2: False}.get(_int(ligne.get("empr_custom_integer")))
        elif champ == "portage_domicile":
            valeur = {"oui": True, "non": False}.get(valeur.casefold())
        elif champ == "date_naissance":
            valeur = valeur or ligne.get("empr_custom_date")
        lecteur[champ] = valeur


class Chargeur:
    """Charge les JSON extraits dans les modèles, dans l'ordre des dépendances."""

    def __init__(self, dossier: Path, limite=None):
        self.dossier = dossier
        self.limite = limite
        self.complements = {}
        self.compteurs = {
            table: Counter(lus=0, crees=0, existants=0, mis_a_jour=0, rejets=0)
            for table in ORDRE
        }
        self.references_manquantes = 0
        self.references_par_table = Counter()
        self.motifs = []
        self.maps = {}

    def verifier(self):
        sites = self._ids(Site, "legacy_idlocation")
        repartition = Counter()
        identifiants = set()
        anomalies = Counter()
        annees = {}
        contacts = {}
        for ligne in _lignes(self.dossier, "empr"):
            cle = _int(ligne.get("id_empr"))
            self.complements[cle] = {}
            annees[cle] = _int(ligne.get("empr_year"))
            login = _texte(ligne.get("empr_login")).strip().casefold()
            contacts[cle] = (login, _texte(ligne.get("empr_mail")))
            if not login:
                anomalies["opac_absent"] += 1
            elif login in identifiants:
                anomalies["opac_doublon"] += 1
            identifiants.add(login)
            site = _int(ligne.get("empr_location"))
            if site not in sites:
                anomalies["site_inconnu"] += 1
            else:
                repartition[site] += 1
        self.codes_obsoletes = []
        for pk, cle, login, mail in Adherent.objects.values_list(
            "pk", "legacy_empr_id", "identifiant_opac", "mail"
        ).order_by().iterator():
            if cle in contacts:
                if contacts[cle] != (login.casefold(), mail):
                    self.codes_obsoletes.append(pk)
            elif login and login.casefold() in identifiants:
                anomalies["opac_doublon"] += 1
        _complements(self.dossier, self.complements)
        for cle, valeurs in self.complements.items():
            saisie = valeurs.get("date_naissance")
            naissance = _naissance(saisie, annees[cle])
            if saisie and not naissance:
                anomalies["naissance_incomplete_ou_invalide"] += 1
            if naissance and annees[cle] and naissance.year != annees[cle]:
                anomalies["annee_incoherente"] += 1
            valeurs["date_naissance"] = naissance
        return dict(sorted(repartition.items())), anomalies

    def _mettre_a_jour(self, modele, lot, champs):
        if not lot:
            return
        noms = [modele._meta.get_field(nom).name for nom in champs]
        # Chaque ligne du CASE SQLite consomme deux paramètres (clé + valeur)
        # par champ, plus la clé du WHERE : on borne le lot.
        max_variables = connection.features.max_query_params or 999
        par_objet = max(1, 2 * len(noms) + 1)
        taille_lot = max(1, min(LOT, max_variables // par_objet))
        with transaction.atomic():
            modele.objects.bulk_update(lot, noms, batch_size=taille_lot)

    def _charger(self, modele, table, cle_modele, cle_source, construire):
        compteur = self.compteurs[table]
        existants = dict(modele.objects.values_list(cle_modele, "pk"))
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
            donnees = construire(ligne)
            if legacy in existants:
                compteur["existants"] += 1
                if existants[legacy] is None:
                    continue
                if champs_maj is None:
                    champs_maj = list(donnees)
                lot_maj.append(modele(pk=existants[legacy], **donnees))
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

    def _ids(self, modele, champ):
        cle = f"ids_{modele.__name__}"
        if cle not in self.maps:
            self.maps[cle] = dict(modele.objects.values_list(champ, "pk"))
        return self.maps[cle]

    def _adherent(self, ligne):
        def fk(carte, valeur):
            identifiant = _int(valeur)
            if identifiant and identifiant not in carte:
                self.references_manquantes += 1
                self.references_par_table["empr"] += 1
                return None
            return carte.get(identifiant)

        annee_naissance = _int(ligne.get("empr_year"))
        valeurs = self.complements[_int(ligne.get("id_empr"))]
        return {
            "identifiant_opac": _texte(ligne.get("empr_login")).strip(),
            "sms_actif": {1: True, 0: False}.get(_int(ligne.get("empr_sms"), None)),
            "ancien_numero": valeurs.get("ancien_numero", ""),
            "date_naissance": valeurs["date_naissance"],
            "lieu_naissance": valeurs.get("lieu_naissance", ""),
            "departement_naissance": valeurs.get("departement_naissance", ""),
            "mailing_animations": valeurs.get("mailing_animations"),
            "portage_domicile": valeurs.get("portage_domicile"),
            "code_barres": _code_barres(ligne.get("empr_cb")),
            "nom": _texte(ligne.get("empr_nom")),
            "prenom": _texte(ligne.get("empr_prenom")),
            "adresse1": _texte(ligne.get("empr_adr1")),
            "adresse2": _texte(ligne.get("empr_adr2")),
            "code_postal": _texte(ligne.get("empr_cp")),
            "ville": _texte(ligne.get("empr_ville")),
            "pays": _texte(ligne.get("empr_pays")),
            "mail": _texte(ligne.get("empr_mail")),
            "tel1": _texte(ligne.get("empr_tel1")),
            "tel2": _texte(ligne.get("empr_tel2")),
            "profession": _texte(ligne.get("empr_prof")),
            "annee_naissance": annee_naissance or None,
            "sexe": _int(ligne.get("empr_sexe")),
            "categorie_id": fk(
                self._ids(CategorieAdherent, "legacy_id_categ_empr"),
                ligne.get("empr_categ"),
            ),
            "code_stat_id": fk(
                self._ids(CodeStatAdherent, "legacy_idcode"),
                ligne.get("empr_codestat"),
            ),
            "statut_id": fk(
                self._ids(StatutAdherent, "legacy_idstatut"),
                ligne.get("empr_statut"),
            ),
            "site_id": fk(
                self._ids(Site, "legacy_idlocation"),
                ligne.get("empr_location"),
            ),
            "date_adhesion": _date(ligne.get("empr_date_adhesion")),
            "date_expiration": _date(ligne.get("empr_date_expiration")),
            "date_fin_blocage": _date(ligne.get("date_fin_blocage")),
            "date_creation": _horodatage(ligne.get("empr_creation")),
            "date_modification": _date(ligne.get("empr_modif")),
            "dernier_pret": _date(ligne.get("last_loan_date")),
            "total_prets": _int(ligne.get("total_loans")),
            "message": _texte(ligne.get("empr_msg")),
            "langue": _langue(ligne.get("empr_lang")),
        }

    def _charger_adhesions(self):
        compteur = self.compteurs["empr_groupe"]
        adherents = self._ids(Adherent, "legacy_empr_id")
        groupes = self._ids(GroupeAdherent, "legacy_id_groupe")
        paires = []
        for ligne in _lignes(self.dossier, "empr_groupe"):
            compteur["lus"] += 1
            empr = _int(ligne.get("empr_id"), None)
            groupe = _int(ligne.get("groupe_id"), None)
            if empr is None or groupe is None:
                compteur["rejets"] += 1
                if len(self.motifs) < MAX_REJETS:
                    self.motifs.append(
                        {"table": "empr_groupe", "motif": "identifiant invalide"}
                    )
                continue
            adherent_pk = adherents.get(empr)
            if groupe == 0 and adherent_pk is not None and 0 not in groupes:
                # PMB enregistre aussi les lecteurs sans groupe.
                compteur["sans_groupe"] += 1
                continue
            groupe_pk = groupes.get(groupe)
            if adherent_pk is None or groupe_pk is None:
                self.references_manquantes += 1
                self.references_par_table["empr_groupe"] += 1
                continue
            paires.append((adherent_pk, groupe_pk))

        paires = list(dict.fromkeys(paires))
        existants = {
            (adherent_id, groupe_id): pk
            for pk, adherent_id, groupe_id in AdhesionGroupe.objects.values_list(
                "pk", "adherent_id", "groupe_id"
            )
        }
        a_creer = [paire for paire in paires if paire not in existants]
        paires_ensemble = set(paires)
        importes = {adherents[cle] for cle in self.complements if cle in adherents}
        obsoletes = [
            pk
            for paire, pk in existants.items()
            if self.limite is None and paire not in paires_ensemble
            and paire[0] in importes
        ]
        compteur["existants"] += len(paires) - len(a_creer)
        with transaction.atomic():
            for debut in range(0, len(obsoletes), LOT):
                AdhesionGroupe.objects.filter(
                    pk__in=obsoletes[debut:debut + LOT]
                ).delete()
            lot = []
            for adherent_pk, groupe_pk in a_creer:
                lot.append(
                    AdhesionGroupe(adherent_id=adherent_pk, groupe_id=groupe_pk)
                )
                if len(lot) >= LOT:
                    AdhesionGroupe.objects.bulk_create(lot)
                    compteur["crees"] += len(lot)
                    lot.clear()
            if lot:
                AdhesionGroupe.objects.bulk_create(lot)
                compteur["crees"] += len(lot)

    def charger(self):
        AccesOpac.objects.filter(adherent_id__in=self.codes_obsoletes).update(
            empreinte=None, expiration=None,
        )
        self._charger(
            CategorieAdherent, "empr_categ", "legacy_id_categ_empr",
            "id_categ_empr",
            lambda ligne: {
                "libelle": _texte(ligne.get("libelle")),
                "duree_adhesion": _int(ligne.get("duree_adhesion"), None),
                "age_min": _int(ligne.get("age_min")),
                "age_max": _int(ligne.get("age_max")),
            },
        )
        self._charger(
            CodeStatAdherent, "empr_codestat", "legacy_idcode", "idcode",
            lambda ligne: {"libelle": _texte(ligne.get("libelle"))},
        )
        self._charger(
            StatutAdherent, "empr_statut", "legacy_idstatut", "idstatut",
            lambda ligne: {
                "libelle": _texte(ligne.get("statut_libelle")),
                "allow_loan": bool(_int(ligne.get("allow_loan"), 1)),
            },
        )
        self._charger(
            GroupeAdherent, "groupe", "legacy_id_groupe", "id_groupe",
            lambda ligne: {"libelle": _texte(ligne.get("libelle_groupe"))},
        )
        self._charger(
            Adherent, "empr", "legacy_empr_id", "id_empr", self._adherent,
        )
        self._charger_adhesions()

    def rapport(self):
        lignes = []
        for table in ORDRE:
            c = self.compteurs[table]
            lignes.append(
                f"{table}: lus={c['lus']} crees={c['crees']} "
                f"existants={c['existants']} mis_a_jour={c['mis_a_jour']} "
                f"rejets={c['rejets']}"
            )
        lignes.append(f"sans_groupe={self.compteurs['empr_groupe']['sans_groupe']}")
        return "\n".join(lignes)


class Command(BaseCommand):
    help = (
        "Importe les adhérents PMB (dump SQL local) : simulation par défaut, "
        "--apply pour écrire."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--source", required=True, help="Chemin du dump PMB (.sql, local)."
        )
        parser.add_argument(
            "--apply", action="store_true",
            help="Écrit en base (défaut : simulation).",
        )
        parser.add_argument(
            "--rejets", default=None,
            help="Fichier JSON local des rejets (sans valeurs personnelles).",
        )
        parser.add_argument(
            "--limite", type=int, default=None,
            help="Nombre maximum de lignes par table.",
        )
        parser.add_argument(
            "--garder-extraction", action="store_true", dest="garder_extraction",
            help="Conserve le dossier temporaire d'extraction.",
        )

    def handle(self, *args, **options):
        chemin = Path(options["source"])
        if not chemin.is_file():
            raise CommandError(f"source introuvable : {chemin}")
        if options["limite"] is not None and options["limite"] < 1:
            raise CommandError("--limite doit être supérieur à zéro")

        dossier = Path(tempfile.mkdtemp(prefix="pmb-adherents-"))
        try:
            compteurs, rejets = extraire(chemin, dossier, options["limite"])
            resume = " ".join(f"{table}={compteurs.get(table, 0)}" for table in ORDRE)
            self.stdout.write(
                f"extraction: {resume} rejets={compteurs.get('rejets', 0)}"
            )
            chargeur = Chargeur(dossier, options["limite"])
            sites, anomalies = chargeur.verifier()
            self.stdout.write(f"sites_pmb={sites} anomalies={dict(anomalies)}")
            if options["apply"]:
                if any(anomalies[k] for k in ("opac_absent", "opac_doublon", "site_inconnu")):
                    raise CommandError("Import annulé : vérifier les sites et les identifiants OPAC.")
                with transaction.atomic():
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
            if options.get("garder_extraction"):
                self.stdout.write(f"extraction conservee dans {dossier}")
            else:
                shutil.rmtree(dossier, ignore_errors=True)
