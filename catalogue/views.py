"""Vues de consultation du catalogue (lecture seule)."""
from urllib.parse import urlencode

from django.core.paginator import Paginator
from django.db.models import (
    CharField,
    Count,
    F,
    IntegerField,
    OuterRef,
    Q,
    Subquery,
)
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme

from accounts.models import AffichageCatalogue, Preferences

from .models import Exemplaire, Notice, Section, Site, StatutExemplaire, TypeDocument
from .services import PaginatorFts, rechercher_notices

NOTICES_PAR_PAGE = 20
EXEMPLAIRES_PAR_PAGE = 20
TAILLE_PAGE_MAX = 100
RELATIONS_EXEMPLAIRE = (
    "notice",
    "bulletin__notice",
    "site",
    "section",
    "statut",
    "type_document",
)
MODES_AFFICHAGE = frozenset(choix.value for choix in AffichageCatalogue)


def _preferences_compte(request, creer=False):
    """Retourne les préférences du compte sans écrire sur un simple GET."""
    if not request.user.is_authenticated:
        return None
    try:
        return request.user.preferences
    except Preferences.DoesNotExist:
        if not creer:
            return None
        preferences, _ = Preferences.objects.get_or_create(compte=request.user)
        return preferences


def _nb_par_page(request, defaut: int) -> int:
    preferences = _preferences_compte(request)
    if preferences is None:
        return defaut
    valeur = getattr(preferences, "nb_per_page_search", 0)
    if not isinstance(valeur, int) or valeur < 1:
        return defaut
    return min(valeur, TAILLE_PAGE_MAX)


def _affichage_catalogue(request) -> str:
    """Mode d'affichage mémorisé, avec repli sur le tableau."""
    preferences = _preferences_compte(request)
    if preferences and preferences.affichage_catalogue in MODES_AFFICHAGE:
        return preferences.affichage_catalogue
    return AffichageCatalogue.TABLEAU


def _redirection_resultats(request):
    """Retourne aux résultats après un changement de mode d'affichage."""
    parametres = {}
    q = (request.POST.get("q") or "").strip()
    if q:
        parametres["q"] = q
    page = (request.POST.get("page") or "").strip()
    if page.isascii() and page.isdigit() and int(page) > 1:
        parametres["page"] = page
    url = reverse("catalogue:index")
    if parametres:
        url = f"{url}?{urlencode(parametres)}"
    return redirect(f"{url}#resultats")


def _url_retour_sure(request, defaut):
    """N'accepte qu'un chemin interne du catalogue pour le lien de retour."""
    candidat = (request.GET.get("next") or "").strip()
    if (
        candidat
        and (candidat == "/catalogue/" or candidat.startswith("/catalogue/"))
        and not candidat.startswith("//")
        and url_has_allowed_host_and_scheme(
            candidat,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        )
    ):
        return candidat
    return defaut


def _identifiant_valide(valeur, identifiants):
    """Renvoie l'identifiant entier s'il fait partie des valeurs autorisées."""
    try:
        identifiant = int(valeur)
    except (TypeError, ValueError):
        return None
    return identifiant if identifiant in identifiants else None


def index(request):
    """Recherche des notices ; aucune liste tant qu'aucun terme n'est saisi."""
    if request.method == "POST":
        affichage = request.POST.get("affichage")
        if request.user.is_authenticated and affichage in MODES_AFFICHAGE:
            preferences = _preferences_compte(request, creer=True)
            if preferences.affichage_catalogue != affichage:
                preferences.affichage_catalogue = affichage
                preferences.save(update_fields=["affichage_catalogue"])
        return _redirection_resultats(request)

    q = request.GET.get("q", "").strip()
    affichage = _affichage_catalogue(request)
    page = None
    if q:
        notices, expression = rechercher_notices(q)
        notices = notices.order_by("titre", "legacy_notice_id")
        par_page = _nb_par_page(request, NOTICES_PAR_PAGE)
        if expression:
            paginator = PaginatorFts(notices, par_page, expression)
        else:
            paginator = Paginator(notices, par_page)
        page = paginator.get_page(request.GET.get("page"))
        nb_directs = (
            Exemplaire.objects.filter(notice_id=OuterRef("pk"))
            .order_by()
            .values("notice_id")
            .annotate(n=Count("*"))
            .values("n")
        )
        nb_via_bulletin = (
            Exemplaire.objects.filter(
                bulletin__notice_id=OuterRef("pk"),
                bulletin__isnull=False,
            )
            .filter(Q(notice_id__isnull=True) | ~Q(notice_id=OuterRef("pk")))
            .order_by()
            .values("bulletin__notice_id")
            .annotate(n=Count("*"))
            .values("n")
        )
        page.object_list = page.object_list.annotate(
            nb_exemplaires=Coalesce(
                Subquery(nb_directs, output_field=IntegerField()), 0
            )
            + Coalesce(
                Subquery(nb_via_bulletin, output_field=IntegerField()), 0
            )
        ).prefetch_related("responsabilites__auteur")
        if affichage == AffichageCatalogue.CARTES:
            type_principal = (
                Exemplaire.objects.filter(
                    Q(notice_id=OuterRef("pk"))
                    | Q(bulletin__notice_id=OuterRef("pk")),
                    type_document__isnull=False,
                )
                .values("type_document__libelle")
                .annotate(n=Count("*"))
                .order_by("-n", "type_document__libelle")
                .values("type_document__libelle")[:1]
            )
            page.object_list = (
                page.object_list.annotate(
                    type_principal=Subquery(
                        type_principal, output_field=CharField()
                    )
                )
                .select_related(
                    "editeur_1", "editeur_2", "collection", "sous_collection"
                )
                .only(
                    "id",
                    "legacy_notice_id",
                    "titre",
                    "annee",
                    "code",
                    "resume",
                    "numero_volume",
                    "editeur_1",
                    "editeur_1__nom",
                    "editeur_2",
                    "editeur_2__nom",
                    "collection",
                    "collection__nom",
                    "sous_collection",
                    "sous_collection__nom",
                )
            )
        else:
            page.object_list = page.object_list.only(
                "id", "legacy_notice_id", "titre", "annee", "code"
            )
    return render(
        request,
        "catalogue/index.html",
        {
            "page": page,
            "q": q,
            "affichage": affichage,
            "retour": request.get_full_path(),
        },
    )


def notice_detail(request, notice_id: int):
    """Fiche d'une notice, de ses auteurs, catégories et exemplaires."""
    notice = get_object_or_404(
        Notice.objects.select_related(
            "editeur_1", "editeur_2", "collection", "sous_collection", "serie"
        ).prefetch_related(
            "responsabilites__auteur",
            "categories",
            "bulletins",
        ),
        legacy_notice_id=notice_id,
    )
    exemplaires = list(
        Exemplaire.objects.filter(
            Q(notice=notice) | Q(bulletin__notice=notice)
        )
        .select_related("site", "section", "statut", "type_document", "bulletin")
        .order_by("legacy_expl_id")
    )
    retour_url = _url_retour_sure(request, reverse("catalogue:index"))
    retour_libelle = (
        "Retour aux exemplaires"
        if retour_url.startswith("/catalogue/exemplaires/")
        else "Retour au catalogue"
    )
    return render(
        request,
        "catalogue/notice_detail.html",
        {
            "notice": notice,
            "exemplaires": exemplaires,
            "retour_url": retour_url,
            "retour_libelle": retour_libelle,
        },
    )


def exemplaires(request):
    """Liste paginée des exemplaires avec recherche, filtres et tri."""
    q = request.GET.get("q", "").strip()

    sites = list(Site.objects.only("pk", "libelle"))
    sections = list(Section.objects.only("pk", "libelle"))
    types_document = list(TypeDocument.objects.only("pk", "libelle"))
    statuts = list(StatutExemplaire.objects.only("pk", "libelle"))

    filtres = {
        "site": _identifiant_valide(request.GET.get("site"), {site.pk for site in sites}),
        "section": _identifiant_valide(
            request.GET.get("section"), {section.pk for section in sections}
        ),
        "type_doc": _identifiant_valide(
            request.GET.get("type_doc"), {type_doc.pk for type_doc in types_document}
        ),
        "statut": _identifiant_valide(
            request.GET.get("statut"), {statut.pk for statut in statuts}
        ),
    }

    tris = {
        "code": (F("code_barres").asc(nulls_last=True), "legacy_expl_id"),
        "cote": ("cote", "legacy_expl_id"),
        "notice": ("notice__titre", "legacy_expl_id"),
        "site": ("site__libelle", "legacy_expl_id"),
        "type_doc": ("type_document__libelle", "legacy_expl_id"),
        "statut": ("statut__libelle", "legacy_expl_id"),
    }
    tri = request.GET.get("tri", "code")
    if tri not in tris:
        tri = "code"

    exemplaires_qs = Exemplaire.objects.all()
    if q:
        exemplaires_qs = exemplaires_qs.filter(
            Q(code_barres__icontains=q) | Q(cote__icontains=q)
        )
    if filtres["site"]:
        exemplaires_qs = exemplaires_qs.filter(site_id=filtres["site"])
    if filtres["section"]:
        exemplaires_qs = exemplaires_qs.filter(section_id=filtres["section"])
    if filtres["type_doc"]:
        exemplaires_qs = exemplaires_qs.filter(type_document_id=filtres["type_doc"])
    if filtres["statut"]:
        exemplaires_qs = exemplaires_qs.filter(statut_id=filtres["statut"])

    exemplaires_qs = exemplaires_qs.order_by(*tris[tri])
    page = Paginator(
        exemplaires_qs, _nb_par_page(request, EXEMPLAIRES_PAR_PAGE)
    ).get_page(request.GET.get("page"))
    # Les tris par libellé ou par titre restent coûteux sur 87 000 lignes :
    # on ne sélectionne d'abord que les identifiants de la page, puis on charge
    # les lignes utiles avec leurs relations.
    identifiants = list(page.object_list.values_list("pk", flat=True))
    lignes = {
        ligne.pk: ligne
        for ligne in Exemplaire.objects.select_related(
            *RELATIONS_EXEMPLAIRE
        ).filter(pk__in=identifiants)
    }
    page.object_list = [lignes[identifiant] for identifiant in identifiants]
    nb_filtres_actifs = sum(valeur is not None for valeur in filtres.values())

    return render(
        request,
        "catalogue/exemplaires.html",
        {
            "page": page,
            "q": q,
            "sites": sites,
            "sections": sections,
            "types_document": types_document,
            "statuts": statuts,
            "filtres": filtres,
            "tri": tri,
            "nb_filtres_actifs": nb_filtres_actifs,
        },
    )
