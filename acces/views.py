"""Gestion des groupes et permissions de pages, réservée aux superusers."""
from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.models import Group, Permission
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404, redirect, render

from accounts.models import Compte

from . import services
from .decorateurs import superuser_requis
from .forms import GroupeAccesForm
from .models import PageAcces
from .registre import codename_permission


def _trier_pages(pages: list[PageAcces]) -> list[PageAcces]:
    return sorted(
        pages,
        key=lambda page: (
            page.groupe.casefold(),
            page.ordre,
            page.libelle.casefold(),
            page.cle,
        ),
    )


def _contexte_formulaire():
    return (
        services.charger_sections_pages(),
        services.comptes_membres_disponibles(),
        services.permissions_transversales(),
    )


CHAMPS_MEMBRE = ("id", "username", "first_name", "last_name", "is_active")
APERCU_MEMBRES = 3


def _groupes_avec_acces():
    """Groupes triés, avec permissions et membres non-superusers préchargés."""
    return services.groupes_ordonnes().prefetch_related(
        Prefetch("permissions", queryset=Permission.objects.all()),
        Prefetch(
            "user_set",
            queryset=Compte.objects.filter(is_superuser=False)
            .only(*CHAMPS_MEMBRE)
            .order_by("username"),
            to_attr="membres_non_superusers",
        ),
    )


def _pages_par_codename() -> dict[str, PageAcces]:
    return {
        codename_permission(page.cle): page for page in PageAcces.objects.all()
    }


def _pages_autorisees(groupe: Group, pages_par_codename: dict) -> list[PageAcces]:
    return _trier_pages(
        [
            pages_par_codename[permission.codename]
            for permission in groupe.permissions.all()
            if permission.codename in pages_par_codename
        ]
    )


def _grouper_pages_par_app(pages: list[PageAcces]) -> list[dict]:
    """Sections par regroupement d'app, dans l'ordre trié des pages."""
    sections: list[dict] = []
    for page in pages:
        if not sections or sections[-1]["groupe"] != page.groupe:
            sections.append({"groupe": page.groupe, "pages": []})
        sections[-1]["pages"].append(page)
    return sections


@superuser_requis
def groupes(request):
    """Liste des groupes avec leurs pages autorisées et un aperçu des membres."""
    services.synchroniser_pages()

    pages_par_codename = _pages_par_codename()
    lignes = []
    for groupe in _groupes_avec_acces():
        pages = _pages_autorisees(groupe, pages_par_codename)
        membres = groupe.membres_non_superusers
        nb_membres = len(membres)
        lignes.append(
            {
                "groupe": groupe,
                "pages": pages,
                "nb_pages": len(pages),
                "membres_apercu": membres[:APERCU_MEMBRES],
                "nb_membres": nb_membres,
                "autres_membres": max(nb_membres - APERCU_MEMBRES, 0),
            }
        )

    return render(
        request,
        "acces/groupes.html",
        {
            "lignes": lignes,
            "nb_pages_detectees": PageAcces.objects.count(),
        },
    )


@superuser_requis
def groupe_detail(request, pk: int):
    """Fiche d'un groupe : pages autorisées et membres."""
    services.synchroniser_pages()
    groupe = get_object_or_404(_groupes_avec_acces(), pk=pk)
    pages = _pages_autorisees(groupe, _pages_par_codename())
    membres = groupe.membres_non_superusers
    permissions_groupe = {
        permission.pk for permission in groupe.permissions.all()
    }
    transversales = [
        entree
        for entree in services.permissions_transversales()
        if entree["permission"].pk in permissions_groupe
    ]
    return render(
        request,
        "acces/groupe_detail.html",
        {
            "groupe": groupe,
            "sections_pages": _grouper_pages_par_app(pages),
            "nb_pages": len(pages),
            "permissions_transversales": transversales,
            "membres": membres,
            "nb_membres": len(membres),
        },
    )


def _rendre_formulaire(request, form: GroupeAccesForm, groupe: Group | None):
    return render(
        request,
        "acces/groupe_form.html",
        {
            "form": form,
            "groupe": groupe,
            "sections_pages": form.sections_pour_gabarit(),
            "permissions_transversales": (
                form.permissions_transversales_pour_gabarit()
            ),
            "membres": form.membres_pour_gabarit(),
        },
    )


@superuser_requis
def groupe_creer(request):
    """Créer un groupe, ses pages autorisées et ses membres."""
    services.synchroniser_pages()
    sections, comptes, transversales = _contexte_formulaire()

    form = GroupeAccesForm(
        request.POST or None,
        sections_pages=sections,
        comptes=comptes,
        permissions_transversales=transversales,
    )
    if request.method == "POST" and form.is_valid():
        groupe = form.enregistrer()
        messages.success(request, f"Le groupe « {groupe.name} » a été créé.")
        return redirect("acces:groupe_detail", pk=groupe.pk)

    return _rendre_formulaire(request, form, None)


@superuser_requis
def groupe_modifier(request, pk: int):
    """Modifier un groupe existant."""
    services.synchroniser_pages()
    groupe = get_object_or_404(Group, pk=pk)
    sections, comptes, transversales = _contexte_formulaire()

    permissions_gerees = services.permissions_pages_qs()
    permissions_transversales_gerees = services.permissions_transversales_qs(
        transversales
    )
    initial = {
        "nom": groupe.name,
        "permissions": list(
            groupe.permissions.filter(pk__in=permissions_gerees.values("pk")).values_list(
                "pk", flat=True
            )
        ),
        "permissions_transversales": list(
            groupe.permissions.filter(
                pk__in=permissions_transversales_gerees.values("pk")
            ).values_list("pk", flat=True)
        ),
        "membres": list(
            groupe.user_set.filter(is_superuser=False).values_list("pk", flat=True)
        ),
    }
    form = GroupeAccesForm(
        request.POST or None,
        initial=initial,
        groupe=groupe,
        sections_pages=sections,
        comptes=comptes,
        permissions_transversales=transversales,
    )
    if request.method == "POST" and form.is_valid():
        groupe = form.enregistrer()
        messages.success(request, f"Le groupe « {groupe.name} » a été mis à jour.")
        return redirect("acces:groupe_detail", pk=groupe.pk)

    return _rendre_formulaire(request, form, groupe)


@superuser_requis
def groupe_supprimer(request, pk: int):
    """Confirmer puis supprimer un groupe (POST uniquement pour l'effet)."""
    services.synchroniser_pages()
    groupe = get_object_or_404(_groupes_avec_acces(), pk=pk)

    if request.method == "POST":
        nom = groupe.name
        groupe.delete()
        messages.success(request, f"Le groupe « {nom} » a été supprimé.")
        return redirect("acces:groupes")

    return render(
        request,
        "acces/groupe_supprimer.html",
        {
            "groupe": groupe,
            "pages": _pages_autorisees(groupe, _pages_par_codename()),
            "membres": groupe.membres_non_superusers,
        },
    )
