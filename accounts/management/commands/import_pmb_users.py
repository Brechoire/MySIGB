"""Importe les comptes PMB ``users`` vers les ``Compte`` MySIGB.

Fonctionne sur Windows et Linux (Python + Django uniquement, aucun appel
système) : ``./env/bin/python manage.py import_pmb_users --source=...``
(Linux) ou ``env\\Scripts\\python.exe manage.py import_pmb_users --source=...``
(Windows).

Règles (confidentialité + sécurité) :
- les secrets PMB (``pwd``, ``user_digest``) ne sont JAMAIS importés ;
- chaque compte créé reçoit un mot de passe inutilisable et
  ``force_password_change=True`` (changement imposé au 1er login) ;
- la sortie n'affiche QUE des comptes (lus/créés/existants/rejetés) et la
  distribution des droits : jamais de noms, logins ni secrets ;
- par défaut : simulation (``--dry-run``), ``--apply`` pour écrire ;
- idempotent : rejouer ne crée aucun doublon (clé = ``legacy_userid``).
"""
import json
from collections import Counter
from datetime import UTC, datetime, time
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import models
from django.utils import timezone

from accounts.models import Compte, Preferences
from catalogue import parsing
from catalogue.models import Site

TABLE = "users"
TAILLE_MAX_INSTRUCTION = 10_000_000  # borne anti-explosion (table users : minuscule)

# Colonne PMB -> champ du profil Preferences (si présente dans l'export).
CHAMPS_PREFERENCES = {
    "nb_per_page_search", "nb_per_page_select", "nb_per_page_gestion",
    "param_popup_ticket", "param_sounds", "param_rfid_activate",
    "param_chat_activate", "param_licence", "deflt_notice_statut",
    "deflt_notice_statut_analysis", "deflt_integration_notice_statut",
    "xmlta_indexation_lang", "deflt_docs_type", "deflt_serials_docs_type",
    "deflt_lenders", "deflt_styles", "deflt_docs_statut", "deflt_docs_codestat",
    "value_deflt_lang", "value_deflt_fonction", "value_deflt_relation",
    "value_deflt_relation_serial",
}


def decode_robuste(brute):
    """Décode une ligne : utf-8 strict, sinon cp1252 (FR Windows), sinon latin-1.

    Retourne (texte, recodee) ; le latin-1 ne peut pas échouer (données
    binaires type BLOB des autres tables : préservées sans planter).
    """
    try:
        return brute.decode("utf-8"), False
    except UnicodeDecodeError:
        pass
    try:
        return brute.decode("cp1252"), True
    except UnicodeDecodeError:
        return brute.decode("latin-1"), True


def convertir_langue(valeur):
    """'fr_FR' -> 'fr' (Django utilise 'fr')."""
    if not valeur:
        return "fr"
    return valeur.split("_")[0].split("-")[0].lower() or "fr"


def convertir_date_reunion(valeur):
    """'2020-01-15' -> datetime UTC (minuit). None si vide/zéro."""
    if not valeur or valeur.startswith("0000"):
        return None
    try:
        jour = datetime.strptime(valeur[:10], "%Y-%m-%d").date()
    except ValueError:
        return None
    return timezone.make_aware(datetime.combine(jour, time.min), UTC)


class Command(BaseCommand):
    """Importe PMB ``users`` (simulation par défaut, ``--apply`` pour écrire)."""

    help = "Importe les comptes PMB (table users) : simulation par défaut, --apply pour écrire."

    def add_arguments(self, parser):
        parser.add_argument("--source", required=True, help="Chemin du dump PMB (.sql, local).")
        parser.add_argument("--apply", action="store_true", help="Écrit en base (défaut : simulation).")
        parser.add_argument("--rejets", default=None, help="Fichier local JSON des rejets (ligne + motif, sans valeurs).")

    def handle(self, *args, **options):
        chemin = Path(options["source"])
        if not chemin.is_file():
            raise CommandError(f"source introuvable : {chemin}")
        lignes = self._extraire_instructions(chemin)
        if not lignes["colonnes"]:
            raise CommandError("bloc CREATE TABLE `users` introuvable dans la source")
        resultat = self._importer(lignes, appliquer=options["apply"])
        self.stdout.write(
            "lus={lus} crees={crees} existants={existants} rejets={rejets} "
            "localisations={localisations} "
            "localisations_inconnues={localisations_inconnues} "
            "lignes_recodees={recodees} mode={mode}".format(
                mode="apply" if options["apply"] else "dry-run",
                recodees=lignes.get("recodees", 0),
                **resultat["compteurs"],
            )
        )
        distribution = " ".join(f"{k}:{v}" for k, v in sorted(resultat["droits"].items()))
        self.stdout.write(f"droits distincts (effectifs) : {distribution or 'aucun'}")
        if options["rejets"] and resultat["motifs"]:
            Path(options["rejets"]).write_text(
                json.dumps(resultat["motifs"], ensure_ascii=False, indent=1), encoding="utf-8"
            )
            self.stdout.write(f"rejets detailles dans {options['rejets']} (local, a ne pas committer)")

    def _extraire_instructions(self, chemin):
        colonnes, requetes = [], []
        recodees = 0

        def decode(brute):
            nonlocal recodees
            texte, recodee = decode_robuste(brute)
            recodees += 1 if recodee else 0
            return texte

        def interesser(ligne):
            m = parsing.CREATE_RE.match(ligne)
            if m:
                return m.group(1) == TABLE
            m = parsing.INSERT_DEBUT_RE.match(ligne)
            return bool(m and m.group(1) == TABLE)

        try:
            with open(chemin, "rb") as f:
                for texte, complet, _ligne in parsing.iter_instructions(
                    f,
                    TAILLE_MAX_INSTRUCTION,
                    decode=decode,
                    interesser=interesser,
                ):
                    if not complet:
                        if parsing.CREATE_RE.match(texte) or (
                            parsing.INSERT_DEBUT_RE.match(texte)
                        ):
                            raise CommandError(
                                "instruction SQL non terminée dans la source"
                            )
                        continue
                    m = parsing.CREATE_RE.match(texte)
                    if m and m.group(1) == TABLE:
                        colonnes = parsing.colonnes_create(texte)
                        continue
                    m = parsing.INSERT_DEBUT_RE.match(texte)
                    if m and m.group(1) == TABLE:
                        requetes.append(texte)
        except ValueError as exc:
            raise CommandError(f"source SQL invalide : {exc}") from exc
        return {"colonnes": colonnes, "requetes": requetes, "recodees": recodees}

    def _importer(self, lignes, appliquer):
        compteurs = Counter(
            lus=0,
            crees=0,
            existants=0,
            rejets=0,
            localisations=0,
            localisations_inconnues=0,
        )
        droits, motifs = Counter(), []
        sites_par_legacy = {
            site.legacy_idlocation: site
            for site in Site.objects.only("pk", "legacy_idlocation")
        }
        for requete in lignes["requetes"]:
            if len(requete) > TAILLE_MAX_INSTRUCTION:
                raise CommandError("instruction INSERT users trop volumineuse, abandon")
            m = parsing.INSERT_RE.match(requete)
            if not m:
                compteurs["rejets"] += 1
                motifs.append({"motif": "INSERT illisible"})
                continue
            explicites = (
                parsing.colonnes_insert(m.group("colonnes"))
                if m.group("colonnes")
                else None
            )
            noms = explicites or lignes["colonnes"]
            if not noms:
                compteurs["rejets"] += 1
                motifs.append({"motif": "colonnes absentes"})
                continue
            try:
                morceaux = list(parsing.iter_tuples(requete[m.end():]))
            except ValueError:
                compteurs["rejets"] += 1
                motifs.append({"motif": "tuple mal formé"})
                continue
            for morceau in morceaux:
                try:
                    valeurs = parsing.decouper_valeurs(morceau)
                except ValueError:
                    compteurs["rejets"] += 1
                    motifs.append({"motif": "tuple mal formé"})
                    continue
                if len(valeurs) != len(noms):
                    compteurs["rejets"] += 1
                    motifs.append({"motif": "nombre de colonnes inattendu"})
                    continue
                ligne = dict(zip(noms, valeurs, strict=True))
                compteurs["lus"] += 1
                droits[ligne.get("rights", 0)] += 1
                site, etat_localisation = self._resoudre_site(
                    ligne, sites_par_legacy
                )
                if etat_localisation == "assignee":
                    compteurs["localisations"] += 1
                elif etat_localisation == "inconnue":
                    compteurs["localisations_inconnues"] += 1
                if appliquer:
                    etat = self._appliquer_ligne(ligne, motifs, site=site)
                    compteurs[etat] += 1
        return {"compteurs": compteurs, "droits": droits, "motifs": motifs}

    @staticmethod
    def _resoudre_site(ligne, sites_par_legacy):
        """Rattache une localisation PMB (users.deflt_docs_location) au Site."""
        valeur = ligne.get("deflt_docs_location")
        if valeur in (None, "", 0, "0"):
            return None, None
        try:
            identifiant = int(valeur)
        except (TypeError, ValueError):
            return None, "inconnue"
        site = sites_par_legacy.get(identifiant)
        if site is None:
            return None, "inconnue"
        return site, "assignee"

    @staticmethod
    def _appliquer_ligne(ligne, motifs, site=None):
        try:
            legacy = int(ligne["userid"])
        except (TypeError, ValueError):
            motifs.append({"motif": "userid invalide"})
            return "rejets"
        existant = Compte.objects.filter(legacy_userid=legacy).first()
        if existant is not None:
            if (
                site is not None
                and not existant.site_defini_manuellement
                and existant.site_id != site.pk
            ):
                existant.site = site
                existant.save(update_fields=["site"])
            return "existants"
        if Compte.objects.filter(username=ligne.get("username") or "").exists():
            motifs.append({"motif": "username déjà pris"})
            return "rejets"
        compte = Compte(
            username=ligne.get("username") or "",
            first_name=ligne.get("prenom") or "",
            last_name=ligne.get("nom") or "",
            langue=convertir_langue(ligne.get("user_lang")),
            legacy_userid=legacy,
            legacy_rights=int(ligne.get("rights") or 0),
            is_staff=True,
            site=site,
        )
        date_reunion = convertir_date_reunion(ligne.get("create_dt"))
        if date_reunion is not None:
            compte.date_joined = date_reunion
        compte.set_unusable_password()
        compte.save()  # crée aussi les préférences (signal)
        prefs = {k: ligne[k] for k in CHAMPS_PREFERENCES if k in ligne and ligne[k] not in (None, "")}
        for champ, valeur in prefs.items():
            champ_modele = Preferences._meta.get_field(champ)
            if isinstance(valeur, str) and not isinstance(
                champ_modele, (models.CharField, models.TextField)
            ):
                try:
                    valeur = int(valeur)
                except ValueError:
                    continue
            if (
                champ == "nb_per_page_search"
                and isinstance(valeur, int)
                and valeur < 10
            ):
                valeur = 20
            setattr(compte.preferences, champ, valeur)
        compte.preferences.save()
        return "crees"
