"""Critères et requêtes partagés des prêts (encours, retards, historique)."""
from __future__ import annotations

from dataclasses import dataclass

from django.db.models import F, Q, QuerySet, Value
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
    "echeance": (
        F("date_retour_prevue").asc(nulls_last=True),
        "date_pret",
        "legacy_idexpl",
    ),
    "adherent": ("adherent__nom", "adherent__prenom", "legacy_idexpl"),
    "titre": (
        Coalesce(
            "exemplaire__notice__titre",
            "exemplaire__bulletin__notice__titre",
            "exemplaire__bulletin__titre",
            Value(""),
        ),
        "legacy_idexpl",
    ),
    "date_pret": (F("date_pret").desc(nulls_last=True), "legacy_idexpl"),
}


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
    sites: list[Site]

    def nb_filtres_actifs(self, *, retard_impose: bool = False) -> int:
        return int(self.site is not None) + int(
            bool(self.statut) and not retard_impose
        )


def lire_recherche(request) -> RecherchePrets:
    """Lit et valide les paramètres GET de la liste des prêts."""
    q = request.GET.get("q", "").strip()[:100]
    sites = list(Site.objects.only("pk", "libelle"))
    site = _identifiant_valide(
        request.GET.get("site"), {site.pk for site in sites}
    )
    statut = request.GET.get("statut", "")
    if statut not in STATUTS:
        statut = ""
    tri = request.GET.get("tri", "echeance")
    if tri not in TRIS:
        tri = "echeance"
    return RecherchePrets(
        q=q, statut=statut, site=site, tri=tri, sites=sites
    )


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
    return prets.order_by(*TRIS[recherche.tri])


def compteurs_prets(aujourdhui=None) -> dict[str, int]:
    """Compteurs globaux affichés en tête des pages de prêts."""
    aujourdhui = aujourdhui or timezone.localdate()
    return {
        "total": Pret.objects.count(),
        "en_retard": Pret.objects.filter(
            date_retour_prevue__lt=aujourdhui
        ).count(),
    }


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
        )
        .order_by(F("date_debut").desc(nulls_last=True), "-legacy_arc_id")
    )
