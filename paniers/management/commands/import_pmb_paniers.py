"""Importe les paniers d'exemplaires PMB en attente de validation.

Simulation par défaut ; ``--apply`` crée ou met à jour les paniers en attente
(``PanierPMBEnAttente``). Les types autres que ``EXPL`` sont comptés et
ignorés. La sortie et le journal de rejets ne contiennent aucune valeur
nominative.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import Compte
from catalogue import parsing
from catalogue.models import Exemplaire
from paniers.import_pmb import (
    commentaire_affichable,
    index_proprietaires,
    proposer_comptes_autorises,
    suggerer_proprietaire,
    texte_affichable,
)
from paniers.models import (
    MotifProprietairePMB,
    PanierPMBEnAttente,
    ProvenancePanier,
    SourcePanierPMB,
)

SOURCE = SourcePanierPMB.CADDIE.value
TABLE_CADDIE = "caddie"
TABLE_CONTENU = "caddie_content"
TAILLE_MAX_INSTRUCTION = 64_000_000
MAX_REJETS = 1000
COLONNES = {
    TABLE_CADDIE: [
        "idcaddie",
        "name",
        "type",
        "comment",
        "autorisations",
        "autorisations_all",
        "caddie_classement",
        "acces_rapide",
        "favorite_color",
        "creation_user_name",
        "creation_date",
    ],
    TABLE_CONTENU: [
        "caddie_id",
        "object_id",
        "content",
        "blob_type",
        "flag",
    ],
}


def _int(valeur, defaut=0):
    if valeur is None or valeur == "":
        return defaut
    try:
        return int(valeur)
    except (TypeError, ValueError):
        return defaut


def extraire(chemin: Path, limite: int | None = None) -> dict:
    """Lit le dump en flux et prépare les paniers EXPL sélectionnés."""
    colonnes: dict[str, list[str]] = {}
    compteurs = Counter()
    rejets: list[dict] = []
    caddies: dict[int, dict] = {}
    contenus: dict[int, list[tuple[object, object]]] = {}

    def rejeter(table: str, motif: str, ligne: int | None = None) -> None:
        compteurs["rejets"] += 1
        if len(rejets) < MAX_REJETS:
            rejet = {"table": table, "motif": motif}
            if ligne is not None:
                rejet["ligne"] = ligne
            rejets.append(rejet)

    def traiter_caddie(ligne: dict, ligne_no: int) -> None:
        compteurs["caddie_lus"] += 1
        identifiant = _int(ligne.get("idcaddie"), 0)
        if identifiant <= 0:
            rejeter(TABLE_CADDIE, "identifiant invalide", ligne_no)
            return
        type_pmb = str(ligne.get("type") or "").strip().upper()
        if type_pmb == "EXPL":
            compteurs["caddie_expl"] += 1
            if identifiant in caddies:
                rejeter(TABLE_CADDIE, "identifiant en double", ligne_no)
                return
            if limite is not None and len(caddies) >= limite:
                compteurs["caddies_limite_ignores"] += 1
                return
            caddies[identifiant] = ligne
        elif type_pmb == "NOTI":
            compteurs["caddie_noti"] += 1
        elif type_pmb == "BULL":
            compteurs["caddie_bull"] += 1
        else:
            compteurs["caddie_autres"] += 1

    def traiter_contenu(ligne: dict, ligne_no: int) -> None:
        compteurs["caddie_content_total_lus"] += 1
        caddie_id = _int(ligne.get("caddie_id"), 0)
        if caddie_id not in caddies:
            return
        compteurs["caddie_content_lus"] += 1
        contenus.setdefault(caddie_id, []).append(
            (ligne.get("object_id"), ligne.get("flag"))
        )

    def traiter_instruction(texte: str, ligne_no: int) -> None:
        m = parsing.INSERT_RE.match(texte)
        if not m:
            rejeter("?", "INSERT illisible", ligne_no)
            return
        table = parsing.INSERT_DEBUT_RE.match(texte).group(1)
        explicites = (
            parsing.colonnes_insert(m.group("colonnes"))
            if m.group("colonnes")
            else None
        )
        noms = explicites or colonnes.get(table)
        if not noms:
            rejeter(table, "CREATE TABLE absent", ligne_no)
            return
        try:
            tuples = list(parsing.iter_tuples(texte[m.end():]))
        except ValueError:
            rejeter(table, "tuple mal formé", ligne_no)
            return
        for morceau in tuples:
            try:
                valeurs = parsing.decouper_valeurs(morceau)
            except ValueError:
                rejeter(table, "tuple mal formé", ligne_no)
                continue
            if len(valeurs) != len(noms):
                rejeter(table, "nombre de colonnes inattendu", ligne_no)
                continue
            ligne = dict(zip(noms, valeurs, strict=True))
            if table == TABLE_CADDIE:
                traiter_caddie(ligne, ligne_no)
            else:
                traiter_contenu(ligne, ligne_no)

    def interesser(ligne: str) -> bool:
        m = parsing.CREATE_RE.match(ligne)
        if m:
            return m.group(1) in COLONNES
        m = parsing.INSERT_DEBUT_RE.match(ligne)
        return bool(m and m.group(1) in COLONNES)

    try:
        with open(chemin, "rb") as flux:
            for texte, complet, ligne_no in parsing.iter_instructions(
                flux,
                TAILLE_MAX_INSTRUCTION,
                decode=parsing.decode_robuste,
                interesser=interesser,
            ):
                if not complet:
                    m = parsing.CREATE_RE.match(texte) or (
                        parsing.INSERT_DEBUT_RE.match(texte)
                    )
                    if m and m.group(1) in COLONNES:
                        rejeter(m.group(1), "instruction non terminée", ligne_no)
                    continue
                m = parsing.CREATE_RE.match(texte)
                if m and m.group(1) in COLONNES:
                    colonnes[m.group(1)] = parsing.colonnes_create(texte)
                    continue
                m = parsing.INSERT_DEBUT_RE.match(texte)
                if m and m.group(1) in COLONNES:
                    traiter_instruction(texte, ligne_no)
    except ValueError as exc:
        raise CommandError(f"dump SQL invalide : {exc}") from exc

    return {
        "caddies": caddies,
        "contenus": contenus,
        "compteurs": compteurs,
        "rejets": rejets,
    }


def _lignes_normalisees(brutes) -> tuple[list[dict], int, int]:
    """Déduplique les lignes par exemplaire et retourne les lignes JSON."""
    par_id: dict[int, dict] = {}
    invalides = 0
    doublons = 0
    for object_id, flag in brutes:
        identifiant = _int(object_id, 0)
        if identifiant <= 0:
            invalides += 1
            continue
        pointe = str(flag).strip() == "1" if flag is not None else False
        if identifiant in par_id:
            doublons += 1
            if pointe:
                par_id[identifiant]["pointe"] = True
            continue
        par_id[identifiant] = {
            "legacy_expl_id": identifiant,
            "pointe": pointe,
        }
    return list(par_id.values()), invalides, doublons


class Command(BaseCommand):
    help = (
        "Importe les paniers d'exemplaires PMB en attente : simulation par "
        "défaut, --apply pour écrire."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--source", required=True, help="Chemin du dump PMB (.sql, local)."
        )
        parser.add_argument(
            "--apply",
            action="store_true",
            help="Écrit les paniers en attente (défaut : simulation).",
        )
        parser.add_argument(
            "--limite",
            type=int,
            default=None,
            help="Nombre maximum de paniers EXPL retenus.",
        )
        parser.add_argument(
            "--rejets",
            default=None,
            help="Fichier JSON local des rejets (sans valeur nominative).",
        )

    def handle(self, *args, **options):
        chemin = Path(options["source"])
        if not chemin.is_file():
            raise CommandError(f"source introuvable : {chemin}")
        if options["limite"] is not None and options["limite"] < 1:
            raise CommandError("--limite doit être supérieur à zéro")

        resultat = extraire(chemin, options["limite"])
        caddies = resultat["caddies"]
        contenus = resultat["contenus"]
        compteurs = resultat["compteurs"]
        rejets = resultat["rejets"]
        appliquer = options["apply"]

        comptes = list(
            Compte.objects.filter(is_superuser=False).only(
                "pk",
                "username",
                "first_name",
                "last_name",
                "is_active",
                "legacy_userid",
            )
        )
        index, par_id = index_proprietaires(comptes)
        comptes_par_legacy = {
            compte.legacy_userid: compte
            for compte in comptes
            if compte.legacy_userid is not None
        }
        comptes_actifs = [compte for compte in comptes if compte.is_active]

        tous_ids = {
            _int(object_id, 0)
            for brutes in contenus.values()
            for object_id, _flag in brutes
            if _int(object_id, 0) > 0
        }
        exemplaires_existants = set(
            Exemplaire.objects.filter(
                legacy_expl_id__in=tous_ids
            ).values_list("legacy_expl_id", flat=True)
        )
        provenances = {
            (source, legacy_id)
            for source, legacy_id in ProvenancePanier.objects.values_list(
                "source", "legacy_id"
            )
        }
        attentes = {
            attente.legacy_id: attente
            for attente in PanierPMBEnAttente.objects.filter(source=SOURCE)
        }

        for legacy_id in sorted(caddies):
            ligne = caddies[legacy_id]
            lignes_json, invalides, doublons = _lignes_normalisees(
                contenus.get(legacy_id, [])
            )
            nb_lignes = len(lignes_json)
            nb_pointes = sum(1 for item in lignes_json if item["pointe"])
            manquants = [
                item["legacy_expl_id"]
                for item in lignes_json
                if item["legacy_expl_id"] not in exemplaires_existants
            ]
            nb_manquants = len(manquants) + invalides
            nom = texte_affichable(ligne.get("name"), max_length=255) or (
                f"Panier PMB {legacy_id}"
            )
            commentaire = commentaire_affichable(ligne.get("comment"))
            proprietaire, motif = suggerer_proprietaire(
                ligne.get("creation_user_name"), index, par_id
            )
            compteurs["lignes_expl"] += nb_lignes
            compteurs["lignes_pointees"] += nb_pointes
            compteurs["lignes_non_pointees"] += nb_lignes - nb_pointes
            compteurs["doublons_lignes"] += doublons
            compteurs["lignes_invalides"] += invalides
            compteurs["references_manquantes"] += nb_manquants
            if motif == MotifProprietairePMB.PROPOSE.value:
                compteurs["proprietaires_proposes"] += 1
            elif motif == MotifProprietairePMB.VIDE.value:
                compteurs["proprietaires_vides"] += 1
            elif motif == MotifProprietairePMB.AMBIGU.value:
                compteurs["proprietaires_ambigus"] += 1
            elif motif == MotifProprietairePMB.INACTIF.value:
                compteurs["proprietaires_inactifs"] += 1
            else:
                compteurs["proprietaires_introuvables"] += 1

            comptes_proposes, inconnus, inactifs = proposer_comptes_autorises(
                ligne.get("autorisations"),
                comptes_par_legacy,
                exclure_id=proprietaire.pk if proprietaire else None,
                autorisations_all=bool(_int(ligne.get("autorisations_all"), 0)),
                tous_comptes_actifs=comptes_actifs,
            )
            compteurs["autorisations_proposees"] += len(comptes_proposes)
            compteurs["autorisations_inconnues"] += inconnus
            compteurs["autorisations_inactives"] += inactifs

            valeurs = {
                "type_pmb": "EXPL",
                "nom": nom,
                "commentaire": commentaire,
                "lignes": lignes_json,
                "nb_lignes": nb_lignes,
                "nb_pointes": nb_pointes,
                "references_manquantes": nb_manquants,
                "complet": nb_manquants == 0,
                "proprietaire_propose": proprietaire,
                "motif_proprietaire": motif,
                "comptes_proposes": comptes_proposes,
            }
            cle = (SOURCE, legacy_id)
            if cle in provenances:
                compteurs["deja_importes"] += 1
                continue
            attente = attentes.get(legacy_id)
            if not appliquer:
                if attente is not None:
                    compteurs["en_attente_existants"] += 1
                else:
                    compteurs["a_creer"] += 1
                continue
            with transaction.atomic():
                if attente is None:
                    PanierPMBEnAttente.objects.create(
                        source=SOURCE,
                        legacy_id=legacy_id,
                        **valeurs,
                    )
                    compteurs["crees"] += 1
                else:
                    for champ, valeur in valeurs.items():
                        setattr(attente, champ, valeur)
                    attente.save()
                    compteurs["mis_a_jour"] += 1

        self._rapporter(compteurs, appliquer)
        if options["rejets"]:
            Path(options["rejets"]).write_text(
                json.dumps(rejets, ensure_ascii=False, indent=1),
                encoding="utf-8",
            )
            self.stdout.write(
                f"rejets detailles dans {options['rejets']} "
                "(local, a ne pas committer)"
            )

    def _rapporter(self, c: Counter, appliquer: bool) -> None:
        self.stdout.write(
            "caddie: lus={lus} EXPL={expl} NOTI={noti} BULL={bull} "
            "autres={autres} limite_ignores={limites}".format(
                lus=c["caddie_lus"],
                expl=c["caddie_expl"],
                noti=c["caddie_noti"],
                bull=c["caddie_bull"],
                autres=c["caddie_autres"],
                limites=c["caddies_limite_ignores"],
            )
        )
        self.stdout.write(
            "lignes EXPL: uniques={uniques} pointees={pointees} "
            "non_pointees={non_pointees} brutees={brutes} doublons={doublons} "
            "invalides={invalides} references_manquantes={manquantes}".format(
                uniques=c["lignes_expl"],
                pointees=c["lignes_pointees"],
                non_pointees=c["lignes_non_pointees"],
                brutes=c["caddie_content_lus"],
                doublons=c["doublons_lignes"],
                invalides=c["lignes_invalides"],
                manquantes=c["references_manquantes"],
            )
        )
        self.stdout.write(
            "proprietaires: proposes={proposes} vides={vides} "
            "ambigus={ambigus} inactifs={inactifs} introuvables={introuvables} "
            "autorisations_proposees={autorisations} "
            "autorisations_inconnues={inconnues} "
            "autorisations_inactives={inactives}".format(
                proposes=c["proprietaires_proposes"],
                vides=c["proprietaires_vides"],
                ambigus=c["proprietaires_ambigus"],
                inactifs=c["proprietaires_inactifs"],
                introuvables=c["proprietaires_introuvables"],
                autorisations=c["autorisations_proposees"],
                inconnues=c["autorisations_inconnues"],
                inactives=c["autorisations_inactives"],
            )
        )
        self.stdout.write(
            "paniers: a_creer={a_creer} crees={crees} "
            "mis_a_jour={mis_a_jour} en_attente={en_attente} "
            "deja_importes={deja_importes} rejets={rejets} "
            "mode={mode}{dry}".format(
                a_creer=c["a_creer"],
                crees=c["crees"],
                mis_a_jour=c["mis_a_jour"],
                en_attente=c["en_attente_existants"],
                deja_importes=c["deja_importes"],
                rejets=c["rejets"],
                mode="apply" if appliquer else "dry-run",
                dry="" if appliquer else " : aucune ecriture",
            )
        )
