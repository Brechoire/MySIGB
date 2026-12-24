"""Vues des paniers d'exemplaires : accès par rôle et partages."""
from __future__ import annotations

from urllib.parse import urlencode

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.functional import cached_property
from django.views.decorators.cache import never_cache
from django.views.decorators.http import (
    require_GET,
    require_http_methods,
    require_POST,
)

from catalogue.models import Exemplaire

from .forms import (
    AjouterExemplaireForm,
    ModifierPartageForm,
    PanierForm,
    PartagePanierForm,
)
from .models import Panier, PartagePanier, RolePanier, TypePanier
from .services import (
    LIGNES_PAR_PAGE,
    PAR_PAGE,
    compteurs_panier,
    lignes_panier,
    liste_paniers,
    modifier_role_partage,
    paniers_accessibles,
    partages_tries_panier,
    role_effectif,
    role_suffisant,
    url_retour_sure,
)
from .services import (
    ajouter_exemplaire as ajouter_exemplaire_au_panier,
)
from .services import supprimer_partage as retirer_partage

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


def _panier_pour(
    request,
    panier_id: int,
    role_minimum: str = RolePanier.LECTEUR,
) -> Panier:
    """Panier accessible au compte avec au moins le rôle demandé.

    404 si le panier n'est pas accessible (sans révéler son existence), 403
    si le rôle effectif est insuffisant.
    """
    panier = get_object_or_404(
        paniers_accessibles(request.user),
        pk=panier_id,
    )
    if not role_suffisant(panier.role_effectif, role_minimum):
        raise PermissionDenied
    return panier


def _partage_du_panier(panier: Panier, partage_id: int) -> PartagePanier:
    return get_object_or_404(
        PartagePanier.objects.select_related("compte", "groupe", "site"),
        pk=partage_id,
        panier=panier,
    )


def _entier_positif(valeur) -> int | None:
    if not isinstance(valeur, str) or not valeur.isascii() or not valeur.isdigit():
        return None
    identifiant = int(valeur)
    return identifiant if identifiant > 0 else None


@never_cache
@require_GET
def index(request):
    """Liste paginée des paniers accessibles au compte connecté."""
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
    """Création d'un panier d'exemplaires privé par défaut."""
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
                "Créez un panier pour regrouper des exemplaires du catalogue. "
                "Il reste privé jusqu'à ce que vous le partagiez avec un "
                "compte, un groupe ou un site."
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
    """Détail d'un panier accessible : compteurs et lignes paginées."""
    panier = _panier_pour(request, panier_id)
    compteurs = compteurs_panier(panier)
    total = compteurs["total"]
    pointes = compteurs["pointes"]
    lignes = lignes_panier(panier)
    page = _PaginatorTotal(
        lignes,
        LIGNES_PAR_PAGE,
        total=total,
    ).get_page(request.GET.get("page"))
    role = panier.role_effectif
    return render(
        request,
        "paniers/detail.html",
        {
            "panier": panier,
            "page": page,
            "nb_lignes": total,
            "nb_pointes": pointes,
            "nb_non_pointes": total - pointes,
            "role_effectif": role,
            "role_libelle": panier.role_effectif_libelle,
            "est_proprietaire": panier.proprietaire_id == request.user.pk,
            "peut_modifier": role_suffisant(role, RolePanier.GESTIONNAIRE),
            "peut_gerer_partages": role_suffisant(
                role, RolePanier.PROPRIETAIRE
            ),
            "peut_supprimer": role_suffisant(role, RolePanier.PROPRIETAIRE),
            "peut_ajouter": role_suffisant(role, RolePanier.CONTRIBUTEUR),
        },
    )


@never_cache
@require_http_methods(["GET", "POST"])
def modifier(request, panier_id: int):
    """Modification du nom et du commentaire, dès le rôle Gestionnaire."""
    panier = _panier_pour(request, panier_id, RolePanier.GESTIONNAIRE)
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
            "intro": "Modifiez le nom ou le commentaire de ce panier.",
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
    panier = _panier_pour(request, panier_id, RolePanier.PROPRIETAIRE)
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
    """Choix d'un panier accessible puis ajout idempotent d'un exemplaire."""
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

    if request.method == "POST":
        form = AjouterExemplaireForm(
            request.POST,
            compte=request.user,
        )
        if form.is_valid():
            panier = form.cleaned_data["panier"]
            if not role_suffisant(panier.role_effectif, RolePanier.CONTRIBUTEUR):
                raise PermissionDenied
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

    paniers_disponibles = form.fields["panier"].queryset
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


def _contexte_partages(
    panier: Panier,
    form: PartagePanierForm | None = None,
) -> dict:
    partages = partages_tries_panier(panier)
    entrees = [
        {
            "partage": partage,
            "form_role": ModifierPartageForm(
                instance=partage,
                auto_id=f"id_partage_{partage.pk}_%s",
            ),
        }
        for partage in partages
    ]
    return {
        "panier": panier,
        "partages": entrees,
        "form": form or PartagePanierForm(panier=panier),
    }


@never_cache
@require_GET
def partages(request, panier_id: int):
    """Gestion des partages d'un panier, réservée au rôle Propriétaire."""
    panier = _panier_pour(request, panier_id, RolePanier.PROPRIETAIRE)
    return render(
        request,
        "paniers/partages.html",
        _contexte_partages(panier),
    )


@never_cache
@require_POST
def ajouter_partage(request, panier_id: int):
    """Ajout POST d'un partage vers un seul destinataire."""
    panier = _panier_pour(request, panier_id, RolePanier.PROPRIETAIRE)
    form = PartagePanierForm(request.POST, panier=panier)
    if form.is_valid():
        try:
            partage = form.enregistrer()
        except ValidationError as exc:
            form.add_error(None, exc.messages)
        else:
            messages.success(
                request,
                (
                    f"Le panier est partagé avec {partage.type_cible_libelle.lower()} "
                    f"{partage.libelle_cible} "
                    f"({partage.get_role_display().lower()})."
                ),
            )
            return redirect("paniers:partages", panier_id=panier.pk)
    return render(
        request,
        "paniers/partages.html",
        _contexte_partages(panier, form),
    )


@never_cache
@require_POST
def modifier_partage(request, panier_id: int, partage_id: int):
    """Modification POST du rôle d'un partage existant."""
    panier = _panier_pour(request, panier_id, RolePanier.PROPRIETAIRE)
    partage = _partage_du_panier(panier, partage_id)
    form = ModifierPartageForm(request.POST, instance=partage)
    if form.is_valid():
        partage = modifier_role_partage(
            partage, form.cleaned_data["role"]
        )
        messages.success(
            request,
            (
                f"Le rôle de {partage.libelle_cible} est maintenant "
                f"« {partage.get_role_display()} »."
            ),
        )
    else:
        messages.error(request, "Le rôle choisi est invalide.")
    return redirect("paniers:partages", panier_id=panier.pk)


@never_cache
@require_POST
def supprimer_partage(request, panier_id: int, partage_id: int):
    """Retrait POST d'un partage, sans supprimer le panier."""
    panier = _panier_pour(request, panier_id, RolePanier.PROPRIETAIRE)
    partage = _partage_du_panier(panier, partage_id)
    libelle = partage.libelle_cible
    retirer_partage(partage)
    messages.success(
        request,
        f"Le partage avec {libelle} a été retiré.",
    )
    if role_effectif(panier, request.user) is None:
        return redirect("paniers:index")
    return redirect("paniers:partages", panier_id=panier.pk)
