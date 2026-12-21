"""Importe les prêts PMB (dump local) vers les modèles de `prets`.

Deux phases : extraction en flux vers des fichiers JSON temporaires, puis
chargement par lots (upsert sur les identifiants PMB). Simulation par défaut
(`--apply` pour écrire). La sortie et le journal de rejets ne contiennent que
des compteurs et des identifiants techniques : jamais de nom, de titre, de
code-barres ni de valeur personnelle.

Colonnes de `pret_archive` volontairement exclues de l'extraction (champs
dénormalisés personnels ou redondants) : ``arc_empr_cp``, ``arc_empr_ville``,
``arc_empr_prof``, ``arc_empr_year``, ``arc_empr_categ``,
``arc_empr_codestat``, ``arc_empr_sexe``, ``arc_empr_statut``,
``arc_empr_location``, ``arc_type_abt``, ``arc_groupe``, ``arc_expl_cote``,
``arc_expl_typdoc``, ``arc_expl_statut``, ``arc_expl_location``,
``arc_expl_location_origine``, ``arc_expl_location_retour``,
``arc_expl_codestat``, ``arc_expl_owner``, ``arc_expl_section``,
``arc_niveau_relance``, ``arc_date_relance``, ``arc_printed``, drapeaux et
champs techniques.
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
from catalogue.models import Bulletin, Exemplaire, Notice
from prets.models import Pret, PretArchive

LOT = 1000
TAILLE_MAX_INSTRUCTION = 16_000_000
MAX_REJETS = 1000

COLONNES = {
    "pret": [
        "pret_idempr", "pret_idexpl", "pret_date", "pret_retour",
        "retour_initial", "niveau_relance", "date_relance",
        "cpt_prolongation", "short_loan_flag", "pret_pnb_flag",
    ],
    "pret_archive": [
        "arc_id", "arc_debut", "arc_fin", "arc_id_empr", "arc_expl_id",
        "arc_expl_notice", "arc_expl_bulletin", "arc_cpt_prolongation",
    ],
}

ORDRE = ["pret", "pret_archive"]


def _int(valeur, defaut=0):
    if valeur is None or valeur == "":
        return defaut
    try:
        return int(valeur)
    except (TypeError, ValueError):
        return defaut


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


def extraire(
    chemin: Path,
    dossier: Path,
    limite=None,
    taille_max=TAILLE_MAX_INSTRUCTION,
):
    """Lit le dump en flux et écrit une ligne JSON par enregistrement cible.

    Retourne ``(compteurs, rejets, tables_vues)`` : ``tables_vues`` liste les
    tables cibles présentes dans le dump (CREATE ou INSERT), pour distinguer
    une source tronquée d'une source sans prêt en cours.
    """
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
    return compteurs, rejets, presentes


def _lignes(dossier: Path, table: str):
    chemin = dossier / f"{table}.jsonl"
    if not chemin.exists():
        return
    with chemin.open(encoding="utf-8") as fichier:
        for ligne in fichier:
            yield json.loads(ligne)


class Chargeur:
    """Résout les liens et charge les prêts extraits par lots."""

    def __init__(self, dossier: Path, limite=None, presentes=()):
        self.dossier = dossier
        self.limite = limite
        self.table_encours_vue = "pret" in set(presentes)
        self.compteurs = {
            table: Counter(lus=0, traites=0, rejets=0) for table in ORDRE
        }
        self.orphelins = Counter()
        self.apercu = {}
        self.purge_estime = None
        self.purge = 0
        self.prets_crees = 0
        self.prets_mis_a_jour = 0
        self.archives_avant = 0
        self.archives_apres = 0
        self.motifs = []
        self.maps = {}

    def _carte(self, modele, champ):
        cle = f"{modele.__name__}_{champ}"
        if cle not in self.maps:
            self.maps[cle] = dict(modele.objects.values_list(champ, "pk"))
        return self.maps[cle]

    def _rejeter(self, table, motif, ligne=None):
        if len(self.motifs) < MAX_REJETS:
            rejet = {"table": table, "motif": motif}
            if ligne is not None:
                rejet["ligne"] = ligne
            self.motifs.append(rejet)

    def verifier(self):
        """Analyse en lecture seule : orphelins, rejets, purge simulée."""
        lus = Counter()
        rejets = Counter()
        ids_source = set()
        adherents = self._carte(Adherent, "legacy_empr_id")
        exemplaires = self._carte(Exemplaire, "legacy_expl_id")
        notices = self._carte(Notice, "legacy_notice_id")
        bulletins = self._carte(Bulletin, "legacy_bulletin_id")

        for ligne in _lignes(self.dossier, "pret"):
            lus["pret"] += 1
            idexpl = _int(ligne.get("pret_idexpl"), None)
            idempr = _int(ligne.get("pret_idempr"), None)
            if idexpl is None or idexpl <= 0 or idempr is None or idempr <= 0:
                rejets["pret"] += 1
                continue
            ids_source.add(idexpl)
            if idempr not in adherents:
                self.orphelins["pret.adherent"] += 1
            if idexpl not in exemplaires:
                self.orphelins["pret.exemplaire"] += 1
        for ligne in _lignes(self.dossier, "pret_archive"):
            lus["pret_archive"] += 1
            arc_id = _int(ligne.get("arc_id"), None)
            if arc_id is None or arc_id <= 0:
                rejets["pret_archive"] += 1
                continue
            idempr = _int(ligne.get("arc_id_empr"))
            idexpl = _int(ligne.get("arc_expl_id"))
            idnotice = _int(ligne.get("arc_expl_notice"))
            idbulletin = _int(ligne.get("arc_expl_bulletin"))
            if idempr > 0 and idempr not in adherents:
                self.orphelins["pret_archive.adherent"] += 1
            if idexpl > 0 and idexpl not in exemplaires:
                self.orphelins["pret_archive.exemplaire"] += 1
            if idnotice > 0 and idnotice not in notices:
                self.orphelins["pret_archive.notice"] += 1
            if idbulletin > 0 and idbulletin not in bulletins:
                self.orphelins["pret_archive.bulletin"] += 1

        self.apercu = {
            table: {"lus": lus[table], "rejets": rejets[table]}
            for table in ORDRE
        }
        if self.table_encours_vue and self.limite is None:
            self.purge_estime = (
                Pret.objects.exclude(legacy_idexpl__in=ids_source).count()
            )
        return self.apercu

    def resume_analyse(self) -> str:
        morceaux = [
            f"{table}_lus={self.apercu[table]['lus']} "
            f"{table}_rejets={self.apercu[table]['rejets']}"
            for table in ORDRE
        ]
        morceaux.append(f"orphelins={dict(sorted(self.orphelins.items()))}")
        if not self.table_encours_vue:
            purge = "non_verifiee"
        elif self.limite is not None:
            purge = "ignoree"
        else:
            purge = self.purge_estime
        morceaux.append(f"purge_simulee={purge}")
        return " ".join(morceaux)

    def _upsert(self, modele, lot, cle_unique):
        if not lot:
            return
        champs = [
            champ.name
            for champ in modele._meta.concrete_fields
            if not champ.primary_key and champ.name != cle_unique
        ]
        max_variables = connection.features.max_query_params or 999
        par_ligne = max(1, len(modele._meta.concrete_fields))
        taille_lot = max(1, min(LOT, len(lot), max_variables // par_ligne))
        with transaction.atomic():
            modele.objects.bulk_create(
                lot,
                update_conflicts=True,
                unique_fields=[cle_unique],
                update_fields=champs,
                batch_size=taille_lot,
            )

    def _pret(self, ligne):
        adherents = self._carte(Adherent, "legacy_empr_id")
        exemplaires = self._carte(Exemplaire, "legacy_expl_id")
        idexpl = _int(ligne.get("pret_idexpl"), None)
        idempr = _int(ligne.get("pret_idempr"), None)
        return {
            "legacy_idexpl": idexpl,
            "legacy_idempr": idempr,
            "adherent_id": adherents.get(idempr),
            "exemplaire_id": exemplaires.get(idexpl),
            "date_pret": _horodatage(ligne.get("pret_date")),
            "date_retour_prevue": _date(ligne.get("pret_retour")),
            "date_retour_initiale": _date(ligne.get("retour_initial")),
            "niveau_relance": max(0, _int(ligne.get("niveau_relance"))),
            "date_relance": _date(ligne.get("date_relance")),
            "nb_prolongations": max(0, _int(ligne.get("cpt_prolongation"))),
            "pret_court": _int(ligne.get("short_loan_flag")) != 0,
            "pret_pnb": _int(ligne.get("pret_pnb_flag")) != 0,
        }

    def _archive(self, ligne):
        adherents = self._carte(Adherent, "legacy_empr_id")
        exemplaires = self._carte(Exemplaire, "legacy_expl_id")
        notices = self._carte(Notice, "legacy_notice_id")
        bulletins = self._carte(Bulletin, "legacy_bulletin_id")
        idempr = max(0, _int(ligne.get("arc_id_empr")))
        idexpl = max(0, _int(ligne.get("arc_expl_id")))
        idnotice = max(0, _int(ligne.get("arc_expl_notice")))
        idbulletin = max(0, _int(ligne.get("arc_expl_bulletin")))
        return {
            "legacy_arc_id": _int(ligne.get("arc_id"), None),
            "date_debut": _horodatage(ligne.get("arc_debut")),
            "date_fin": _horodatage(ligne.get("arc_fin")),
            "legacy_idempr": idempr,
            "legacy_idexpl": idexpl,
            "legacy_idnotice": idnotice,
            "legacy_idbulletin": idbulletin,
            "adherent_id": adherents.get(idempr) if idempr else None,
            "exemplaire_id": exemplaires.get(idexpl) if idexpl else None,
            "notice_id": notices.get(idnotice) if idnotice else None,
            "bulletin_id": bulletins.get(idbulletin) if idbulletin else None,
            "nb_prolongations": max(0, _int(ligne.get("arc_cpt_prolongation"))),
        }

    def _charger_prets(self):
        compteur = self.compteurs["pret"]
        avant = Pret.objects.count()
        lot = []
        ids_source = set()
        for ligne in _lignes(self.dossier, "pret"):
            compteur["lus"] += 1
            idexpl = _int(ligne.get("pret_idexpl"), None)
            idempr = _int(ligne.get("pret_idempr"), None)
            if idexpl is None or idexpl <= 0 or idempr is None or idempr <= 0:
                compteur["rejets"] += 1
                self._rejeter("pret", "identifiant invalide")
                continue
            lot.append(Pret(**self._pret(ligne)))
            ids_source.add(idexpl)
            compteur["traites"] += 1
            if len(lot) >= LOT:
                self._upsert(Pret, lot, "legacy_idexpl")
                lot.clear()
        if lot:
            self._upsert(Pret, lot, "legacy_idexpl")
        self.prets_crees = max(0, Pret.objects.count() - avant)
        self.prets_mis_a_jour = max(
            0, compteur["traites"] - self.prets_crees
        )
        if self.table_encours_vue and self.limite is None:
            disparus = Pret.objects.exclude(legacy_idexpl__in=ids_source)
            self.purge = disparus.count()
            if self.purge:
                disparus.delete()

    def _charger_archives(self):
        compteur = self.compteurs["pret_archive"]
        self.archives_avant = PretArchive.objects.count()
        lot = []
        for ligne in _lignes(self.dossier, "pret_archive"):
            compteur["lus"] += 1
            arc_id = _int(ligne.get("arc_id"), None)
            if arc_id is None or arc_id <= 0:
                compteur["rejets"] += 1
                self._rejeter("pret_archive", "identifiant invalide")
                continue
            lot.append(PretArchive(**self._archive(ligne)))
            compteur["traites"] += 1
            if len(lot) >= LOT:
                self._upsert(PretArchive, lot, "legacy_arc_id")
                lot.clear()
        if lot:
            self._upsert(PretArchive, lot, "legacy_arc_id")
        self.archives_apres = PretArchive.objects.count()

    def charger(self):
        self._charger_prets()
        self._charger_archives()

    def _etat_purge(self) -> str:
        if not self.table_encours_vue:
            return "non_verifiee (table pret absente)"
        if self.limite is not None:
            return "ignoree (--limite)"
        return str(self.purge)

    def rapport(self) -> str:
        pret = self.compteurs["pret"]
        archive = self.compteurs["pret_archive"]
        archives_nouvelles = max(
            0, self.archives_apres - self.archives_avant
        )
        archives_maj = max(0, archive["traites"] - archives_nouvelles)
        lignes = [
            f"pret: lus={pret['lus']} traites={pret['traites']} "
            f"crees={self.prets_crees} mis_a_jour={self.prets_mis_a_jour} "
            f"rejets={pret['rejets']} purge={self._etat_purge()} "
            f"en_base={Pret.objects.count()}",
            f"pret_archive: lus={archive['lus']} traites={archive['traites']} "
            f"nouveaux={archives_nouvelles} mis_a_jour={archives_maj} "
            f"rejets={archive['rejets']} en_base={self.archives_apres}",
            f"orphelins={dict(sorted(self.orphelins.items()))}",
        ]
        return "\n".join(lignes)


class Command(BaseCommand):
    help = (
        "Importe les prêts PMB (dump SQL local) : encours et historique. "
        "Simulation par défaut, --apply pour écrire."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--source", required=True,
            help="Chemin du dump PMB (.sql, local).",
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
            "--garder-extraction", action="store_true",
            dest="garder_extraction",
            help="Conserve le dossier temporaire d'extraction.",
        )

    def handle(self, *args, **options):
        chemin = Path(options["source"])
        if not chemin.is_file():
            raise CommandError(f"source introuvable : {chemin}")
        if options["limite"] is not None and options["limite"] < 1:
            raise CommandError("--limite doit être supérieur à zéro")

        dossier = Path(tempfile.mkdtemp(prefix="pmb-prets-"))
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
            chargeur.verifier()
            self.stdout.write(
                "analyse: " + chargeur.resume_analyse()
            )
            if options["apply"]:
                chargeur.charger()
                self.stdout.write(chargeur.rapport())
                self.stdout.write("mode=apply")
                rejets.extend(chargeur.motifs)
            else:
                self.stdout.write("mode=dry-run : aucune ecriture")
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
            if options.get("garder_extraction"):
                self.stdout.write(f"extraction conservee dans {dossier}")
            else:
                shutil.rmtree(dossier, ignore_errors=True)
