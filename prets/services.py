"""Critères et requêtes partagés des prêts (encours, retards, historique)."""
from __future__ import annotations

from dataclasses import dataclass

from django.db.models import Count, F, Min, Q, QuerySet, Value
from django.db.models.functions import Coalesce
from django.utils import timezone

from catalogue.models import Site

from .models import Pret, PretArchive

PAR_PAGE = 20

STATUTS = {
    "": "Tous les prêts en cours",
    "a_jour": "À jour",
    "en_retard": "En retard",
}

TRIS = {
    "echeance": {
        "asc": (
            F("date_retour_prevue").asc(nulls_last=True),
            "date_pret",
            "legacy_idexpl",
        ),
        "desc": (
            F("date_retour_prevue").desc(nulls_last=True),
            "-date_pret",
            "-legacy_idexpl",
        ),
    },
    "adherent": {
        "asc": ("adherent__nom", "adherent__prenom", "legacy_idexpl"),
        "desc": ("-adherent__nom", "-adherent__prenom", "-legacy_idexpl"),
    },
    "titre": {
        "asc": (
            Coalesce(
                "exemplaire__notice__titre",
                "exemplaire__bulletin__notice__titre",
                "exemplaire__bulletin__titre",
                Value(""),
            ),
            "legacy_idexpl",
        ),
        "desc": (
            Coalesce(
                "exemplaire__notice__titre",
                "exemplaire__bulletin__notice__titre",
                "exemplaire__bulletin__titre",
                Value(""),
            ).desc(),
            "-legacy_idexpl",
        ),
    },
    "exemplaire": {
        "asc": (
            F("exemplaire__cote").asc(nulls_last=True),
            F("exemplaire__code_barres").asc(nulls_last=True),
            "legacy_idexpl",
        ),
        "desc": (
            F("exemplaire__cote").desc(nulls_last=True),
            F("exemplaire__code_barres").desc(nulls_last=True),
            "-legacy_idexpl",
        ),
    },
    "date_pret": {
        "asc": (F("date_pret").asc(nulls_last=True), "legacy_idexpl"),
        "desc": (F("date_pret").desc(nulls_last=True), "-legacy_idexpl"),
    },
    # Le retard croît quand la date de retour prévue diminue.
    "retard": {
        "asc": (F("date_retour_prevue").desc(nulls_last=True), "legacy_idexpl"),
        "desc": (
            F("date_retour_prevue").asc(nulls_last=True),
            "-legacy_idexpl",
        ),
    },
}

SENS_DEFAUT = {
    "echeance": "asc",
    "adherent": "asc",
    "titre": "asc",
    "exemplaire": "asc",
    "date_pret": "desc",
    "retard": "asc",
}

COLONNES_TRI = (
    "adherent",
    "titre",
    "exemplaire",
    "date_pret",
    "echeance",
    "retard",
)


def _identifiant_valide(valeur, identifiants):
    try:
        identifiant = int(valeur)
    except (TypeError, ValueError):
        return None
    return identifiant if identifiant in identifiants else None


@dataclass(frozen=True)
class RecherchePrets:
    """Critères validés de la liste des prêts en cours ou en retard."""

    q: str
    statut: str
    site: int | None
    tri: str
    sens: str
    sites: list[Site]
    site_impose: int | None = None

    def nb_filtres_actifs(self, *, retard_impose: bool = False) -> int:
        return int(
            self.site is not None and self.site_impose is None
        ) + int(bool(self.statut) and not retard_impose)


PARAMS_RECHERCHE_PRETS = ("q", "site", "statut", "tri", "sens")


def recherche_demandee(request) -> bool:
    """Indique si une liste de prêts a été demandée explicitement.

    La simple ouverture de ``/prets/`` ou de ``/prets/retards/`` n'affiche pas
    la liste : il faut valider le formulaire de recherche (même sans critère,
    ce qui envoie au moins ``q=``) ou fournir un critère ou un tri dans l'URL.
    """
    return any(param in request.GET for param in PARAMS_RECHERCHE_PRETS)


def site_impose_pour(compte) -> int | None:
    """Localisation imposée aux retards : celle du compte, sinon toutes.

    Les superusers et les comptes sans localisation voient tous les sites.
    """
    if compte is None or not getattr(compte, "is_authenticated", False):
        return None
    if getattr(compte, "is_superuser", False):
        return None
    return getattr(compte, "site_id", None)


def lire_recherche(
    request, *, site_impose: int | None = None
) -> RecherchePrets:
    """Lit et valide les paramètres GET de la liste des prêts.

    Lorsque ``site_impose`` est fourni, il remplace toute localisation
    demandée dans l'URL (compte non-superuser lié à une localisation).
    """
    q = request.GET.get("q", "").strip()[:100]
    sites = list(Site.objects.only("pk", "libelle"))
    if site_impose is None:
        site = _identifiant_valide(
            request.GET.get("site"), {site.pk for site in sites}
        )
    else:
        site = site_impose
    statut = request.GET.get("statut", "")
    if statut not in STATUTS:
        statut = ""
    tri = request.GET.get("tri", "echeance")
    if tri not in TRIS:
        tri = "echeance"
    sens = request.GET.get("sens", SENS_DEFAUT[tri])
    if sens not in ("asc", "desc"):
        sens = SENS_DEFAUT[tri]
    return RecherchePrets(
        q=q,
        statut=statut,
        site=site,
        tri=tri,
        sens=sens,
        sites=sites,
        site_impose=site_impose,
    )


def liens_tri(recherche: RecherchePrets) -> dict[str, dict]:
    """État et cible de chaque en-tête de colonne triable."""
    liens = {}
    for cle in COLONNES_TRI:
        actif = recherche.tri == cle
        sens_suivant = (
            ("desc" if recherche.sens == "asc" else "asc")
            if actif
            else SENS_DEFAUT[cle]
        )
        liens[cle] = {
            "cle": cle,
            "actif": actif,
            "sens": recherche.sens if actif else "",
            "sens_suivant": sens_suivant,
            "aria_sort": (
                ("ascending" if recherche.sens == "asc" else "descending")
                if actif
                else "none"
            ),
        }
    return liens


def filtrer_prets(
    recherche: RecherchePrets, *, retard_impose: bool = False
) -> QuerySet[Pret]:
    """Applique recherche multi-mots, filtres, tri et retard imposé."""
    prets = Pret.objects.select_related(
        "adherent",
        "exemplaire__notice",
        "exemplaire__bulletin__notice",
        "exemplaire__site",
    )
    for terme in recherche.q.split():
        prets = prets.filter(
            Q(adherent__nom__icontains=terme)
            | Q(adherent__prenom__icontains=terme)
            | Q(adherent__code_barres__icontains=terme)
            | Q(exemplaire__code_barres__icontains=terme)
            | Q(exemplaire__cote__icontains=terme)
            | Q(exemplaire__notice__titre__icontains=terme)
            | Q(exemplaire__bulletin__titre__icontains=terme)
            | Q(exemplaire__bulletin__notice__titre__icontains=terme)
        )
    aujourdhui = timezone.localdate()
    statut = "en_retard" if retard_impose else recherche.statut
    if statut == "en_retard":
        prets = prets.filter(date_retour_prevue__lt=aujourdhui)
    elif statut == "a_jour":
        prets = prets.filter(
            Q(date_retour_prevue__isnull=True)
            | Q(date_retour_prevue__gte=aujourdhui)
        )
    if recherche.site is not None:
        prets = prets.filter(exemplaire__site_id=recherche.site)
    return prets.order_by(*TRIS[recherche.tri][recherche.sens])


def compteurs_prets(aujourdhui=None) -> dict[str, int | float]:
    """Compteurs globaux affichés en tête des pages de prêts."""
    aujourdhui = aujourdhui or timezone.localdate()
    total = Pret.objects.count()
    en_retard = Pret.objects.filter(
        date_retour_prevue__lt=aujourdhui
    ).count()
    return {
        "total": total,
        "en_retard": en_retard,
        "taux_retard": round(en_retard * 100 / total, 1) if total else 0.0,
    }


def chiffres_retards(prets: QuerySet[Pret], aujourdhui=None) -> dict[str, int]:
    """Agrège les retards d'un ensemble de prêts déjà filtré.

    Une échéance inconnue ou arrivant aujourd'hui n'est jamais un retard :
    l'appelant fournit les prêts en retard à compter.
    """
    aujourdhui = aujourdhui or timezone.localdate()
    resultats = prets.aggregate(
        nb_retards=Count("id"),
        nb_adherents=Count("legacy_idempr", distinct=True),
        plus_ancienne=Min("date_retour_prevue"),
    )
    plus_ancienne = resultats["plus_ancienne"]
    return {
        "nb_retards": resultats["nb_retards"],
        "nb_adherents": resultats["nb_adherents"],
        "retard_max_jours": (
            (aujourdhui - plus_ancienne).days if plus_ancienne else 0
        ),
    }


def statistiques_retards(
    aujourdhui=None, site_id: int | None = None
) -> dict[str, int]:
    """Chiffres des prêts en retard, sur tous sites ou pour une localisation."""
    aujourdhui = aujourdhui or timezone.localdate()
    prets = Pret.objects.filter(date_retour_prevue__lt=aujourdhui)
    if site_id is not None:
        prets = prets.filter(exemplaire__site_id=site_id)
    return chiffres_retards(prets, aujourdhui=aujourdhui)


def prets_en_cours_adherent(adherent) -> QuerySet[Pret]:
    """Prêts en cours d'un adhérent, échéance la plus proche en tête."""
    return (
        Pret.objects.filter(adherent=adherent)
        .select_related(
            "exemplaire__notice",
            "exemplaire__bulletin__notice",
            "exemplaire__site",
        )
        .order_by(F("date_retour_prevue").asc(nulls_last=True), "legacy_idexpl")
    )


def historique_adherent(adherent) -> QuerySet[PretArchive]:
    """Historique des prêts d'un adhérent, du plus récent au plus ancien."""
    return (
        PretArchive.objects.filter(adherent=adherent)
        .select_related(
            "notice",
            "bulletin__notice",
            "exemplaire__notice",
            "exemplaire__bulletin__notice",
            "exemplaire__site",
        )
        .order_by(F("date_debut").desc(nulls_last=True), "-legacy_arc_id")
    )
