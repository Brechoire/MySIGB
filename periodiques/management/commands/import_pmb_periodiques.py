"""Importe les abonnements et la circulation des périodiques depuis PMB.

Tables lues : ``abts_status``, ``abts_abts``, ``serialcirc``,
``serialcirc_diff``, ``serialcirc_expl`` et ``serialcirc_circ``. Simulation
par défaut (transaction annulée), ``--apply`` pour écrire. L'import est
idempotent grâce aux identifiants ``legacy_*`` ; seules les lignes importées
(identifiant PMB non nul) absentes de la source sont purgées.

Les listes virtuelles, les groupes de destinataires, les états clôturés et les
demandes de reproduction/réservation sont ignorés et comptés. La sortie et le
journal des rejets ne contiennent que des compteurs et des motifs, jamais de
nom ni de coordonnées.
"""
import json
import shutil
import tempfile
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone

from adherents.models import Adherent
from catalogue import parsing
from catalogue.models import Exemplaire, Notice, Site
from periodiques.models import (
    Abonnement,
    DestinataireCirculation,
    EtapeCirculation,
    ExemplaireCirculation,
    ListeCirculation,
)

LOT = 1000
TAILLE_MAX_INSTRUCTION = 16_000_000
MAX_REJETS = 1000

COLONNES = {
    "abts_status": [
        "abts_status_id",
        "abts_status_bulletinage_active",
    ],
    "abts_abts": [
        "abt_id",
        "abt_name",
        "num_notice",
        "location_id",
        "date_debut",
        "date_fin",
        "abt_status",
    ],
    "serialcirc": [
        "id_serialcirc",
        "num_serialcirc_abt",
        "serialcirc_type",
        "serialcirc_virtual",
        "serialcirc_duration",
        "serialcirc_checked",
        "serialcirc_no_ret",
    ],
    "serialcirc_diff": [
        "id_serialcirc_diff",
        "num_serialcirc_diff_serialcirc",
        "serialcirc_diff_empr_type",
        "num_serialcirc_diff_empr",
        "serialcirc_diff_duration",
        "serialcirc_diff_order",
    ],
    "serialcirc_expl": [
        "id_serialcirc_expl",
        "num_serialcirc_expl_id",
        "num_serialcirc_expl_serialcirc",
        "serialcirc_expl_bulletine_date",
        "serialcirc_expl_state_circ",
        "serialcirc_expl_start_date",
    ],
    "serialcirc_circ": [
        "id_serialcirc_circ",
        "num_serialcirc_circ_diff",
        "num_serialcirc_circ_expl",
        "num_serialcirc_circ_empr",
        "serialcirc_circ_order",
        "serialcirc_circ_expected_date",
        "serialcirc_circ_pointed_date",
    ],
}

ORDRE = [
    "abts_status",
    "abts_abts",
    "serialcirc",
    "serialcirc_diff",
    "serialcirc_expl",
    "serialcirc_circ",
]

TYPES_CIRCULATION = {0: "rotative", 1: "etoile"}
ETATS_ACTIFS = {0: ExemplaireCirculation.Etat.A_FAIRE_CIRCULER, 1: ExemplaireCirculation.Etat.EN_CIRCULATION}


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


def extraire(chemin: Path, dossier: Path, limite=None):
    """Lit le dump en flux et écrit une ligne JSON par enregistrement cible."""
    colonnes = {}
    fichiers = {}
    presentes = set()
    compteurs = Counter()
    rejets = []

    def sortie(table):
        if table not in fichiers:
            fichiers[table] = (dossier / f"{table}.jsonl").open(
                "w", encoding="utf-8"
            )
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
            presentes.add(m.group(1))
            colonnes[m.group(1)] = parsing.colonnes_create(texte)
            return

        debut = parsing.INSERT_DEBUT_RE.match(texte)
        table = debut.group(1) if debut else "?"
        m = parsing.INSERT_RE.match(texte)
        if not m or table not in COLONNES:
            rejeter(table, "INSERT illisible", ligne)
            return
        presentes.add(table)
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

    def interesser(ligne_texte):
        m = parsing.CREATE_RE.match(ligne_texte)
        if m:
            return m.group(1) in COLONNES
        m = parsing.INSERT_DEBUT_RE.match(ligne_texte)
        return bool(m and m.group(1) in COLONNES)

    try:
        with open(chemin, "rb") as flux:
            try:
                for texte, complet, ligne in parsing.iter_instructions(
                    flux, TAILLE_MAX_INSTRUCTION, interesser=interesser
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
    return compteurs, rejets, presentes


def _lignes(dossier: Path, table: str):
    chemin = dossier / f"{table}.jsonl"
    if not chemin.exists():
        return
    with chemin.open(encoding="utf-8") as fichier:
        for ligne in fichier:
            yield json.loads(ligne)


class Chargeur:
    """Résout les liens, charge les tables cibles et applique la purge."""

    def __init__(self, dossier: Path, limite=None, presentes=()):
        self.dossier = dossier
        self.limite = limite
        self.presentes = set(presentes)
        self.compteurs = {
            table: Counter(lus=0, traites=0, rejets=0) for table in ORDRE
        }
        self.ignores = Counter()
        self.orphelins = Counter()
        self.purges = Counter()
        self.crees = Counter()
        self.mis_a_jour = Counter()
        self.ids_sources = {table: set() for table in ORDRE}
        self.motifs = []
        self.maps = {}

    def _rejeter(self, table, motif, ligne=None):
        if len(self.motifs) < MAX_REJETS:
            rejet = {"table": table, "motif": motif}
            if ligne is not None:
                rejet["ligne"] = ligne
            self.motifs.append(rejet)

    def _carte(self, modele, champ):
        cle = f"{modele.__name__}_{champ}"
        if cle not in self.maps:
            self.maps[cle] = dict(
                modele.objects.exclude(**{f"{champ}__isnull": True}).values_list(
                    champ, "pk"
                )
            )
        return self.maps[cle]

    def _upsert(self, modele, lot, cle_unique, table):
        if not lot:
            return
        avec_legacy = [champ.name for champ in modele._meta.concrete_fields]
        if cle_unique in avec_legacy:
            avec_legacy.remove(cle_unique)
        if "id" in avec_legacy:
            avec_legacy.remove("id")
        max_variables = connection.features.max_query_params or 999
        par_ligne = max(1, len(modele._meta.concrete_fields))
        taille_lot = max(1, min(LOT, len(lot), max_variables // par_ligne))
        avant = modele.objects.count()
        with transaction.atomic():
            modele.objects.bulk_create(
                lot,
                update_conflicts=True,
                unique_fields=[cle_unique],
                update_fields=avec_legacy,
                batch_size=taille_lot,
            )
        apres = modele.objects.count()
        crees = max(0, apres - avant)
        self.crees[table] += crees
        self.mis_a_jour[table] += max(0, len(lot) - crees)

    def _charger_statuts(self):
        compteur = self.compteurs["abts_status"]
        actifs = {}
        for ligne in _lignes(self.dossier, "abts_status"):
            compteur["lus"] += 1
            identifiant = _int(ligne.get("abts_status_id"), None)
            if identifiant is None or identifiant <= 0:
                compteur["rejets"] += 1
                self._rejeter("abts_status", "identifiant invalide")
                continue
            actifs[identifiant] = (
                _int(ligne.get("abts_status_bulletinage_active"), 1) != 0
            )
            compteur["traites"] += 1
        return actifs

    def _charger_abonnements(self, statuts_actifs):
        table = "abts_abts"
        compteur = self.compteurs[table]
        notices = self._carte(Notice, "legacy_notice_id")
        sites = self._carte(Site, "legacy_idlocation")
        lot = []
        for ligne in _lignes(self.dossier, table):
            compteur["lus"] += 1
            abt_id = _int(ligne.get("abt_id"), None)
            if abt_id is None or abt_id <= 0:
                compteur["rejets"] += 1
                self._rejeter(table, "identifiant invalide")
                continue
            notice_id = notices.get(_int(ligne.get("num_notice")))
            site_id = sites.get(_int(ligne.get("location_id")))
            if notice_id is None or site_id is None:
                self.orphelins[
                    "abonnement.notice" if notice_id is None else "abonnement.site"
                ] += 1
                compteur["rejets"] += 1
                self._rejeter(table, "référence introuvable")
                continue
            self.ids_sources[table].add(abt_id)
            lot.append(
                Abonnement(
                    legacy_abt_id=abt_id,
                    nom=_texte(ligne.get("abt_name"))[:255]
                    or f"Abonnement {abt_id}",
                    periodique_id=notice_id,
                    site_id=site_id,
                    date_debut=_date(ligne.get("date_debut")),
                    date_fin=_date(ligne.get("date_fin")),
                    actif=statuts_actifs.get(
                        _int(ligne.get("abt_status")), True
                    ),
                )
            )
            compteur["traites"] += 1
            if len(lot) >= LOT:
                self._upsert(Abonnement, lot, "legacy_abt_id", table)
                lot.clear()
        self._upsert(Abonnement, lot, "legacy_abt_id", table)

    def _charger_listes(self):
        table = "serialcirc"
        compteur = self.compteurs[table]
        abonnements = self._carte(Abonnement, "legacy_abt_id")
        lot = []
        for ligne in _lignes(self.dossier, table):
            compteur["lus"] += 1
            liste_id = _int(ligne.get("id_serialcirc"), None)
            if liste_id is None or liste_id <= 0:
                compteur["rejets"] += 1
                self._rejeter(table, "identifiant invalide")
                continue
            if _int(ligne.get("serialcirc_virtual"), 0) != 0:
                self.ignores["listes_virtuelles"] += 1
                continue
            abonnement_id = abonnements.get(
                _int(ligne.get("num_serialcirc_abt"))
            )
            if abonnement_id is None:
                self.orphelins["liste.abonnement"] += 1
                compteur["rejets"] += 1
                self._rejeter(table, "abonnement introuvable")
                continue
            type_source = _int(ligne.get("serialcirc_type"), 0)
            type_circulation = TYPES_CIRCULATION.get(type_source)
            if type_circulation is None:
                compteur["rejets"] += 1
                self._rejeter(table, "type de circulation inconnu")
                continue
            self.ids_sources[table].add(liste_id)
            lot.append(
                ListeCirculation(
                    legacy_serialcirc_id=liste_id,
                    abonnement_id=abonnement_id,
                    type_circulation=type_circulation,
                    sans_retour=_int(ligne.get("serialcirc_no_ret"), 0) != 0,
                    pointage_obligatoire=(
                        _int(ligne.get("serialcirc_checked"), 0) != 0
                    ),
                    duree_consultation=max(
                        0, _int(ligne.get("serialcirc_duration"), 0)
                    ),
                )
            )
            compteur["traites"] += 1
            if len(lot) >= LOT:
                self._upsert(ListeCirculation, lot, "legacy_serialcirc_id", table)
                lot.clear()
        self._upsert(ListeCirculation, lot, "legacy_serialcirc_id", table)

    def _charger_destinataires(self):
        table = "serialcirc_diff"
        compteur = self.compteurs[table]
        listes = self._carte(ListeCirculation, "legacy_serialcirc_id")
        adherents = self._carte(Adherent, "legacy_empr_id")
        ordres_pris = {
            (liste_id, ordre): legacy_diff
            for liste_id, ordre, legacy_diff in DestinataireCirculation.objects.values_list(
                "liste_id", "ordre", "legacy_serialcirc_diff_id"
            )
        }
        lot = []
        for ligne in _lignes(self.dossier, table):
            compteur["lus"] += 1
            diff_id = _int(ligne.get("id_serialcirc_diff"), None)
            if diff_id is None or diff_id <= 0:
                compteur["rejets"] += 1
                self._rejeter(table, "identifiant invalide")
                continue
            if _int(ligne.get("serialcirc_diff_empr_type"), 0) != 0:
                self.ignores["destinataires_groupes"] += 1
                continue
            liste_id = listes.get(
                _int(ligne.get("num_serialcirc_diff_serialcirc"))
            )
            adherent_id = adherents.get(
                _int(ligne.get("num_serialcirc_diff_empr"))
            )
            if liste_id is None or adherent_id is None:
                self.orphelins[
                    "destinataire.liste"
                    if liste_id is None
                    else "destinataire.adherent"
                ] += 1
                compteur["rejets"] += 1
                self._rejeter(table, "référence introuvable")
                continue
            ordre = max(0, _int(ligne.get("serialcirc_diff_order"), 0))
            if ordres_pris.get((liste_id, ordre), diff_id) != diff_id:
                compteur["rejets"] += 1
                self._rejeter(table, "ordre en doublon")
                continue
            ordres_pris[(liste_id, ordre)] = diff_id
            duree = _int(ligne.get("serialcirc_diff_duration"), 0)
            self.ids_sources[table].add(diff_id)
            lot.append(
                DestinataireCirculation(
                    legacy_serialcirc_diff_id=diff_id,
                    liste_id=liste_id,
                    adherent_id=adherent_id,
                    ordre=ordre,
                    duree_consultation=duree if duree > 0 else None,
                )
            )
            compteur["traites"] += 1
            if len(lot) >= LOT:
                self._upsert(
                    DestinataireCirculation,
                    lot,
                    "legacy_serialcirc_diff_id",
                    table,
                )
                lot.clear()
        self._upsert(
            DestinataireCirculation, lot, "legacy_serialcirc_diff_id", table
        )

    def _charger_exemplaires_circulation(self):
        table = "serialcirc_expl"
        compteur = self.compteurs[table]
        listes = self._carte(ListeCirculation, "legacy_serialcirc_id")
        exemplaires = self._carte(Exemplaire, "legacy_expl_id")
        par_legacy_expl = dict(
            ExemplaireCirculation.objects.exclude(
                legacy_serialcirc_expl_id__isnull=True
            ).values_list("legacy_serialcirc_expl_id", "exemplaire_id")
        )
        exemplaire_vers_legacy = {
            expl_id: legacy
            for legacy, expl_id in par_legacy_expl.items()
        }
        lot = []
        for ligne in _lignes(self.dossier, table):
            compteur["lus"] += 1
            legacy_id = _int(ligne.get("id_serialcirc_expl"), None)
            if legacy_id is None or legacy_id <= 0:
                compteur["rejets"] += 1
                self._rejeter(table, "identifiant invalide")
                continue
            etat_source = _int(ligne.get("serialcirc_expl_state_circ"), 0)
            if etat_source not in ETATS_ACTIFS:
                self.ignores["etats_clotures"] += 1
                continue
            exemplaire_id = exemplaires.get(
                _int(ligne.get("num_serialcirc_expl_id"))
            )
            liste_id = listes.get(
                _int(ligne.get("num_serialcirc_expl_serialcirc"))
            )
            if exemplaire_id is None or liste_id is None:
                self.orphelins[
                    "suivi.exemplaire"
                    if exemplaire_id is None
                    else "suivi.liste"
                ] += 1
                compteur["rejets"] += 1
                self._rejeter(table, "référence introuvable")
                continue
            ancien_expl = par_legacy_expl.get(legacy_id)
            if ancien_expl is not None and ancien_expl != exemplaire_id:
                exemplaire_vers_legacy.pop(ancien_expl, None)
            autre_legacy = exemplaire_vers_legacy.get(exemplaire_id)
            if autre_legacy is not None and autre_legacy != legacy_id:
                compteur["rejets"] += 1
                self._rejeter(table, "exemplaire déjà suivi")
                continue
            par_legacy_expl[legacy_id] = exemplaire_id
            exemplaire_vers_legacy[exemplaire_id] = legacy_id
            self.ids_sources[table].add(legacy_id)
            lot.append(
                ExemplaireCirculation(
                    legacy_serialcirc_expl_id=legacy_id,
                    exemplaire_id=exemplaire_id,
                    liste_id=liste_id,
                    etat=ETATS_ACTIFS[etat_source],
                    date_bulletinage=_horodatage(
                        ligne.get("serialcirc_expl_bulletine_date")
                    ),
                    date_debut=_date(ligne.get("serialcirc_expl_start_date")),
                )
            )
            compteur["traites"] += 1
            if len(lot) >= LOT:
                self._upsert(
                    ExemplaireCirculation,
                    lot,
                    "legacy_serialcirc_expl_id",
                    table,
                )
                lot.clear()
        self._upsert(
            ExemplaireCirculation, lot, "legacy_serialcirc_expl_id", table
        )

    def _charger_etapes(self):
        table = "serialcirc_circ"
        compteur = self.compteurs[table]
        suivis = {
            expl_legacy: (pk, liste_id)
            for expl_legacy, pk, liste_id in ExemplaireCirculation.objects.filter(
                legacy_serialcirc_expl_id__isnull=False
            )
            .values_list(
                "exemplaire__legacy_expl_id",
                "pk",
                "liste_id",
            )
            .distinct()
        }
        destinataires_par_legacy = {
            legacy: (pk, liste_id)
            for legacy, pk, liste_id in DestinataireCirculation.objects.filter(
                legacy_serialcirc_diff_id__isnull=False
            ).values_list("legacy_serialcirc_diff_id", "pk", "liste_id")
        }
        destinataires_par_couple = {
            (liste_id, adherent_id): pk
            for pk, liste_id, adherent_id in DestinataireCirculation.objects.values_list(
                "pk", "liste_id", "adherent_id"
            )
        }
        adherents = self._carte(Adherent, "legacy_empr_id")
        lot = []
        for ligne in _lignes(self.dossier, table):
            compteur["lus"] += 1
            legacy_id = _int(ligne.get("id_serialcirc_circ"), None)
            if legacy_id is None or legacy_id <= 0:
                compteur["rejets"] += 1
                self._rejeter(table, "identifiant invalide")
                continue
            suivi = suivis.get(_int(ligne.get("num_serialcirc_circ_expl")))
            if suivi is None:
                self.orphelins["etape.circulation"] += 1
                compteur["rejets"] += 1
                self._rejeter(table, "suivi introuvable")
                continue
            suivi_id, liste_id = suivi
            diff_legacy = _int(ligne.get("num_serialcirc_circ_diff"), None)
            destinataire = (
                destinataires_par_legacy.get(diff_legacy)
                if diff_legacy
                else None
            )
            if destinataire is not None and destinataire[1] != liste_id:
                destinataire = None
            if destinataire is None:
                adherent_id = adherents.get(
                    _int(ligne.get("num_serialcirc_circ_empr"))
                )
                if adherent_id is not None:
                    dest_pk = destinataires_par_couple.get(
                        (liste_id, adherent_id)
                    )
                    if dest_pk is not None:
                        destinataire = (dest_pk, liste_id)
            if destinataire is None:
                self.orphelins["etape.destinataire"] += 1
                compteur["rejets"] += 1
                self._rejeter(table, "destinataire introuvable")
                continue
            self.ids_sources[table].add(legacy_id)
            lot.append(
                EtapeCirculation(
                    legacy_serialcirc_circ_id=legacy_id,
                    exemplaire_circulation_id=suivi_id,
                    destinataire_id=destinataire[0],
                    ordre=max(0, _int(ligne.get("serialcirc_circ_order"), 0)),
                    date_prevue=_date(ligne.get("serialcirc_circ_expected_date")),
                    date_pointage=_date(ligne.get("serialcirc_circ_pointed_date")),
                )
            )
            compteur["traites"] += 1
            if len(lot) >= LOT:
                self._upsert(
                    EtapeCirculation,
                    lot,
                    "legacy_serialcirc_circ_id",
                    table,
                )
                lot.clear()
        self._upsert(
            EtapeCirculation, lot, "legacy_serialcirc_circ_id", table
        )

    def _purger(self, modele, champ, table, cle_purge):
        if self.limite is not None or table not in self.presentes:
            return
        qs = modele.objects.exclude(**{f"{champ}__isnull": True}).exclude(
            **{f"{champ}__in": self.ids_sources[table]}
        )
        nombre = qs.count()
        if nombre:
            qs.delete()
            self.purges[cle_purge] += nombre

    def _purger_tout(self):
        self._purger(
            EtapeCirculation,
            "legacy_serialcirc_circ_id",
            "serialcirc_circ",
            "etapes_circulation",
        )
        self._purger(
            DestinataireCirculation,
            "legacy_serialcirc_diff_id",
            "serialcirc_diff",
            "destinataires_circulation",
        )
        self._purger(
            ExemplaireCirculation,
            "legacy_serialcirc_expl_id",
            "serialcirc_expl",
            "exemplaires_circulation",
        )
        self._purger(
            ListeCirculation,
            "legacy_serialcirc_id",
            "serialcirc",
            "listes_circulation",
        )
        self._purger(
            Abonnement,
            "legacy_abt_id",
            "abts_abts",
            "abonnements",
        )

    def charger(self):
        statuts_actifs = self._charger_statuts()
        self._charger_abonnements(statuts_actifs)
        self._charger_listes()
        self._charger_destinataires()
        self._charger_exemplaires_circulation()
        self._charger_etapes()
        self._purger_tout()

    def rapport(self) -> str:
        lignes = []
        for table in ORDRE:
            compteur = self.compteurs[table]
            lignes.append(
                f"{table}: lus={compteur['lus']} traites={compteur['traites']} "
                f"crees={self.crees[table]} mis_a_jour={self.mis_a_jour[table]} "
                f"rejets={compteur['rejets']}"
            )
        if self.ignores:
            lignes.append(f"ignores={dict(sorted(self.ignores.items()))}")
        lignes.append(f"orphelins={dict(sorted(self.orphelins.items()))}")
        if self.purges:
            lignes.append(f"purges={dict(sorted(self.purges.items()))}")
        lignes.append(
            "en_base="
            f"abonnements:{Abonnement.objects.count()} "
            f"listes:{ListeCirculation.objects.count()} "
            f"destinataires:{DestinataireCirculation.objects.count()} "
            f"suivis:{ExemplaireCirculation.objects.count()} "
            f"etapes:{EtapeCirculation.objects.count()}"
        )
        return "\n".join(lignes)


class Command(BaseCommand):
    help = (
        "Importe les abonnements et la circulation des périodiques PMB "
        "(dump SQL local). Simulation par défaut, --apply pour écrire."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--source",
            required=True,
            help="Chemin du dump PMB (.sql, local).",
        )
        parser.add_argument(
            "--apply",
            action="store_true",
            help="Écrit en base (défaut : simulation par transaction annulée).",
        )
        parser.add_argument(
            "--rejets",
            default=None,
            help="Fichier JSON local des rejets (sans valeurs personnelles).",
        )
        parser.add_argument(
            "--limite",
            type=int,
            default=None,
            help="Nombre maximum de lignes par table.",
        )

    def handle(self, *args, **options):
        chemin = Path(options["source"])
        if not chemin.is_file():
            raise CommandError(f"source introuvable : {chemin}")
        if options["limite"] is not None and options["limite"] < 1:
            raise CommandError("--limite doit être supérieur à zéro")

        dossier = Path(tempfile.mkdtemp(prefix="pmb-periodiques-"))
        try:
            compteurs, rejets, presentes = extraire(
                chemin, dossier, options["limite"]
            )
            resume = " ".join(
                f"{table}={compteurs.get(table, 0)}" for table in ORDRE
            )
            self.stdout.write(
                f"extraction: {resume} rejets={compteurs.get('rejets', 0)}"
            )
            chargeur = Chargeur(dossier, options["limite"], presentes)
            if options["apply"]:
                chargeur.charger()
                self.stdout.write(chargeur.rapport())
                self.stdout.write("mode=apply")
            else:
                with transaction.atomic():
                    chargeur.charger()
                    transaction.set_rollback(True)
                self.stdout.write(chargeur.rapport())
                self.stdout.write("mode=dry-run : aucune ecriture")
            rejets.extend(chargeur.motifs)
            if options["rejets"]:
                Path(options["rejets"]).write_text(
                    json.dumps(rejets, ensure_ascii=False, indent=1),
                    encoding="utf-8",
                )
                self.stdout.write(
                    f"rejets detailles dans {options['rejets']} "
                    "(local, a ne pas committer)"
                )
        finally:
            shutil.rmtree(dossier, ignore_errors=True)
