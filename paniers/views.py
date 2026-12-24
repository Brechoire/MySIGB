"""Vues des paniers privés d'exemplaires."""
from __future__ import annotations

from urllib.parse import urlencode

from django.contrib import messages
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.functional import cached_property
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods

from catalogue.models import Exemplaire

from .forms import AjouterExemplaireForm, PanierForm
from .models import Panier, TypePanier
from .services import (
    LIGNES_PAR_PAGE,
    PAR_PAGE,
    compteurs_panier,
    lignes_panier,
    liste_paniers,
    paniers_prives,
    url_retour_sure,
)
from .services import (
    ajouter_exemplaire as ajouter_exemplaire_au_panier,
)

RELATIONS_EXEMPLAIRE = (
    "notice",
    "bulletin__notice",
    "site",
    "section",
    "type_document",
    "statut",
)


class _PaginatorTotal(Paginator):
    """Paginator dont le total a déjà été compté par une agrégation."""

    def __init__(self, object_list, per_page: int, total: int, **kwargs):
        self._total = total
        super().__init__(object_list, per_page, **kwargs)

    @cached_property
    def count(self) -> int:
        return self._total


def _panier_prive(request, panier_id: int) -> Panier:
    """Panier du compte connecté, ou 404 sans révéler son existence."""
    return get_object_or_404(
        paniers_prives(request.user),
        pk=panier_id,
    )


def _entier_positif(valeur) -> int | None:
    if not isinstance(valeur, str) or not valeur.isascii() or not valeur.isdigit():
        return None
    identifiant = int(valeur)
    return identifiant if identifiant > 0 else None


@never_cache
@require_GET
def index(request):
    """Liste paginée des paniers privés du compte connecté."""
    paniers = liste_paniers(request.user)
    page = Paginator(paniers, PAR_PAGE).get_page(request.GET.get("page"))
    return render(
        request,
        "paniers/index.html",
        {
            "page": page,
            "nb_paniers": page.paginator.count,
        },
    )


@never_cache
@require_http_methods(["GET", "POST"])
def creer(request):
    """Création d'un panier privé d'exemplaires."""
    next_url = url_retour_sure(request)
    retour_url = next_url or reverse("paniers:index")
    if request.method == "POST":
        form = PanierForm(request.POST)
        if form.is_valid():
            panier = form.save(commit=False)
            panier.proprietaire = request.user
            panier.type = TypePanier.EXEMPLAIRES
            panier.save()
            messages.success(request, f"Le panier « {panier.nom} » a été créé.")
            cible = url_retour_sure(
                request,
                reverse("paniers:detail", args=[panier.pk]),
            )
            return redirect(cible)
    else:
        form = PanierForm()
    return render(
        request,
        "paniers/form.html",
        {
            "form": form,
            "panier": None,
            "titre": "Nouveau panier",
            "intro": (
                "Créez un panier privé pour regrouper des exemplaires du "
                "catalogue. Vous seul pourrez y accéder."
            ),
            "submit_label": "Créer le panier",
            "retour_url": retour_url,
            "retour_libelle": "Retour aux paniers",
            "next_url": next_url,
        },
    )


@never_cache
@require_GET
def detail(request, panier_id: int):
    """Détail d'un panier privé : compteurs et lignes paginées."""
    panier = _panier_prive(request, panier_id)
    compteurs = compteurs_panier(panier)
    total = compteurs["total"]
    pointes = compteurs["pointes"]
    lignes = lignes_panier(panier)
    page = _PaginatorTotal(
        lignes,
        LIGNES_PAR_PAGE,
        total=total,
    ).get_page(request.GET.get("page"))
    return render(
        request,
        "paniers/detail.html",
        {
            "panier": panier,
            "page": page,
            "nb_lignes": total,
            "nb_pointes": pointes,
            "nb_non_pointes": total - pointes,
        },
    )


@never_cache
@require_http_methods(["GET", "POST"])
def modifier(request, panier_id: int):
    """Modification du nom et du commentaire d'un panier privé."""
    panier = _panier_prive(request, panier_id)
    next_url = url_retour_sure(request)
    retour_url = next_url or reverse("paniers:detail", args=[panier.pk])
    if request.method == "POST":
        form = PanierForm(request.POST, instance=panier)
        if form.is_valid():
            modifie = form.has_changed()
            panier = form.save()
            if modifie:
                messages.success(request, "Le panier a été mis à jour.")
            else:
                messages.info(request, "Aucune modification à enregistrer.")
            return redirect(
                url_retour_sure(
                    request,
                    reverse("paniers:detail", args=[panier.pk]),
                )
            )
    else:
        form = PanierForm(instance=panier)
    return render(
        request,
        "paniers/form.html",
        {
            "form": form,
            "panier": panier,
            "titre": "Modifier le panier",
            "intro": "Modifiez le nom ou le commentaire de ce panier privé.",
            "submit_label": "Enregistrer les modifications",
            "retour_url": retour_url,
            "retour_libelle": f"Retour au panier « {panier.nom} »",
            "next_url": next_url,
        },
    )


@never_cache
@require_http_methods(["GET", "POST"])
def supprimer(request, panier_id: int):
    """Confirmation et suppression d'un panier, sans toucher aux fiches."""
    panier = _panier_prive(request, panier_id)
    if request.method == "POST":
        nom = panier.nom
        panier.delete()
        messages.success(
            request,
            (
                f"Le panier « {nom} » a été supprimé. "
                "Les fiches des exemplaires sont conservées."
            ),
        )
        return redirect("paniers:index")
    return render(
        request,
        "paniers/confirmer_suppression.html",
        {
            "panier": panier,
            "nb_lignes": panier.lignes_exemplaires.count(),
        },
    )


@never_cache
@require_http_methods(["GET", "POST"])
def ajouter_exemplaire(request):
    """Choix d'un panier privé puis ajout idempotent d'un exemplaire."""
    identifiant = _entier_positif(
        request.POST.get("exemplaire") or request.GET.get("exemplaire")
    )
    if identifiant is None:
        raise Http404("Exemplaire introuvable.")
    exemplaire = get_object_or_404(
        Exemplaire.objects.select_related(*RELATIONS_EXEMPLAIRE),
        pk=identifiant,
    )

    next_url = url_retour_sure(request)
    retour_url = next_url or reverse("paniers:index")
    paniers_disponibles = list(
        paniers_prives(request.user).order_by("-modifie_le", "-pk")
    )

    if request.method == "POST":
        form = AjouterExemplaireForm(
            request.POST,
            compte=request.user,
        )
        if form.is_valid():
            panier = form.cleaned_data["panier"]
            _ligne, creee = ajouter_exemplaire_au_panier(
                panier,
                exemplaire,
                request.user,
            )
            if creee:
                messages.success(
                    request,
                    f"Exemplaire ajouté au panier « {panier.nom} ».",
                )
            else:
                messages.info(
                    request,
                    (
                        "Cet exemplaire est déjà présent dans le panier "
                        f"« {panier.nom} »."
                    ),
                )
            return redirect("paniers:detail", panier_id=panier.pk)
    else:
        form = AjouterExemplaireForm(
            compte=request.user,
        )

    lien_ajout = reverse("paniers:ajouter_exemplaire")
    url_ajout = f"{lien_ajout}?{urlencode({'exemplaire': exemplaire.pk, 'next': retour_url})}"
    lien_creation = (
        f"{reverse('paniers:creer')}?{urlencode({'next': url_ajout})}"
    )

    return render(
        request,
        "paniers/ajouter.html",
        {
            "exemplaire": exemplaire,
            "form": form,
            "paniers_disponibles": paniers_disponibles,
            "retour_url": retour_url,
            "next_url": next_url,
            "lien_creation": lien_creation,
        },
    )
