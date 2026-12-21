"""Critères et requêtes partagés de la recherche emprunteur."""
from __future__ import annotations

from dataclasses import dataclass

from django.db.models import Count, F, Q, QuerySet, Value
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme

from catalogue.models import Site

from .models import Adherent, CategorieAdherent, StatutAdherent

PAR_PAGE = 20
MAX_SUGGESTIONS = 8

TRIS = {
    "nom": ("nom", "prenom", "legacy_empr_id"),
    "prenom": ("prenom", "nom", "legacy_empr_id"),
    "code": (F("code_barres").asc(nulls_last=True), "legacy_empr_id"),
    "adhesion": (
        F("date_adhesion").asc(nulls_last=True),
        "nom",
        "prenom",
        "legacy_empr_id",
    ),
    "expiration": (
        F("date_expiration").asc(nulls_last=True),
        "nom",
        "prenom",
        "legacy_empr_id",
    ),
}


def _identifiant_valide(valeur, identifiants):
    try:
        identifiant = int(valeur)
    except (TypeError, ValueError):
        return None
    return identifiant if identifiant in identifiants else None


def _filtres_valides(parametres):
    """Vérifie les identifiants fournis en un aller-retour, sans cache périmé."""
    filtres = dict.fromkeys(("categorie", "site", "statut"))
    controles = []
    for cle, modele in (
        ("categorie", CategorieAdherent),
        ("site", Site),
        ("statut", StatutAdherent),
    ):
        valeur = parametres.get(cle)
        if not valeur:
            continue
        try:
            identifiant = int(valeur)
        except (TypeError, ValueError):
            continue
        if not 0 < identifiant < 2**63:
            continue
        filtres[cle] = identifiant
        controles.append(
            modele.objects.filter(pk=identifiant).order_by().values_list(Value(cle), flat=True)
        )
    if not controles:
        return filtres
    # Les modèles ont des tris par défaut incompatibles avec UNION sous SQLite.
    requete = controles[0]
    if len(controles) > 1:
        requete = requete.union(*controles[1:], all=True).order_by()
    valides = set(requete)
    return {cle: valeur if cle in valides else None for cle, valeur in filtres.items()}


@dataclass(frozen=True)
class RechercheAdherents:
    """Critères validés d'une recherche ou de suggestions d'adhérents."""

    q: str
    filtres: dict[str, int | None]
    tri: str
    categories: list[CategorieAdherent]
    sites: list[Site]
    statuts: list[StatutAdherent]
    site_explicite: bool = False

    @property
    def nb_filtres_actifs(self) -> int:
        return sum(
            valeur is not None
            for cle, valeur in self.filtres.items()
            if cle != "site" or self.site_explicite
        )

    @property
    def a_des_criteres(self) -> bool:
        return bool(self.q or self.nb_filtres_actifs or self.tri != "nom")


def url_retour_sure(request, defaut: str = "") -> str:
    """Retourne l'URL ``next`` locale et sûre, sinon la valeur par défaut."""
    retour = request.POST.get("next") or request.GET.get("next")
    if retour and url_has_allowed_host_and_scheme(
        retour,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return retour
    return defaut


def localisation_par_defaut(compte) -> int | None:
    """Localisation proposée par défaut : celle du compte, sinon toutes."""
    if compte is None or not getattr(compte, "is_authenticated", False):
        return None
    if getattr(compte, "is_superuser", False):
        return None
    return getattr(compte, "site_id", None)


def recherche_demandee(request) -> bool:
    """Indique si la requête comporte un critère ou un tri explicite."""
    if request.GET.get("q", "").strip()[:100]:
        return True
    if any(
        request.GET.get(champ, "").strip()
        for champ in ("categorie", "site", "statut")
    ):
        return True
    tri = request.GET.get("tri", "nom")
    return bool(tri and tri != "nom")


def lire_recherche(
    request,
    *,
    compte=None,
    avec_referentiels: bool = False,
) -> RechercheAdherents:
    """Lit et valide les paramètres GET communs à la liste et aux suggestions.

    Sans référentiels demandés, seuls les filtres réellement fournis sont
    validés : l'affichage initial et les suggestions sans filtre ne déclenchent
    aucune requête sur les tables de référentiel. Sans paramètre ``site`` dans
    l'URL, la localisation du compte non-superadmin sert de valeur par défaut
    sans être comptée comme un filtre explicite.
    """
    q = request.GET.get("q", "").strip()[:100]
    site_fourni = "site" in request.GET
    valeur_site = (
        request.GET.get("site")
        if site_fourni
        else localisation_par_defaut(compte)
    )

    if avec_referentiels:
        categories = list(CategorieAdherent.objects.only("pk", "libelle"))
        sites = list(Site.objects.only("pk", "libelle"))
        statuts = list(StatutAdherent.objects.only("pk", "libelle"))
        filtres = {
            "categorie": _identifiant_valide(
                request.GET.get("categorie"),
                {categorie.pk for categorie in categories},
            ),
            "site": _identifiant_valide(
                valeur_site, {site.pk for site in sites}
            ),
            "statut": _identifiant_valide(
                request.GET.get("statut"),
                {statut.pk for statut in statuts},
            ),
        }
    else:
        categories = []
        sites = []
        statuts = []
        filtres = _filtres_valides(request.GET)
        if not site_fourni:
            filtres["site"] = valeur_site

    tri = request.GET.get("tri", "nom")
    if tri not in TRIS:
        tri = "nom"

    return RechercheAdherents(
        q=q,
        filtres=filtres,
        tri=tri,
        categories=categories,
        sites=sites,
        statuts=statuts,
        site_explicite=site_fourni,
    )


def filtrer_adherents(
    recherche: RechercheAdherents,
    *,
    suggestions: bool = False,
    avec_prets: bool = False,
) -> QuerySet[Adherent]:
    """Applique la recherche multi-mots, les filtres et le tri à la liste."""
    relations = ["statut", "site"]
    champs = [
        "legacy_empr_id", "nom", "prenom", "code_barres", "date_expiration",
        "site__libelle", "statut__libelle",
    ]
    if not suggestions:
        relations.append("categorie")
        # Site.__str__ utilise l'identifiant PMB quand le libellé est vide.
        champs.extend(["site__legacy_idlocation", "categorie__libelle", "statut__allow_loan"])
    adherents = Adherent.objects.select_related(*relations).only(*champs)
    for terme in recherche.q.split():
        adherents = adherents.filter(
            Q(nom__icontains=terme)
            | Q(prenom__icontains=terme)
            | Q(code_barres__icontains=terme)
            | Q(ancien_numero__iexact=terme)
        )
    if recherche.filtres["categorie"]:
        adherents = adherents.filter(categorie_id=recherche.filtres["categorie"])
    if recherche.filtres["site"]:
        adherents = adherents.filter(site_id=recherche.filtres["site"])
    if recherche.filtres["statut"]:
        adherents = adherents.filter(statut_id=recherche.filtres["statut"])
    if avec_prets and not suggestions:
        aujourdhui = timezone.localdate()
        adherents = adherents.annotate(
            nb_prets_en_cours=Count("prets_en_cours", distinct=True),
            nb_retards=Count(
                "prets_en_cours",
                filter=Q(prets_en_cours__date_retour_prevue__lt=aujourdhui),
                distinct=True,
            ),
        )
    return adherents.order_by(*TRIS[recherche.tri])


def rechercher_carte(code_barres: str, *, site_id: int | None = None) -> QuerySet[Adherent]:
    """Lecture exacte par douchette. Une carte PMB peut avoir plusieurs titulaires."""
    code = code_barres.strip()
    if not code:
        return Adherent.objects.none()
    cartes = Adherent.objects.filter(code_barres=code)
    if site_id is not None:
        cartes = cartes.filter(site_id=site_id)
    return cartes
