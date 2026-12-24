"""Services des paniers privés : requêtes, compteurs et ajout idempotent."""
from __future__ import annotations

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, Q, QuerySet
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme

from .models import LigneExemplaire, Panier, TypePanier

PAR_PAGE = 20
LIGNES_PAR_PAGE = 20


def paniers_prives(compte) -> QuerySet[Panier]:
    """Paniers d'exemplaires appartenant strictement au compte donné."""
    return Panier.objects.filter(
        proprietaire=compte,
        type=TypePanier.EXEMPLAIRES,
    )


def liste_paniers(compte) -> QuerySet[Panier]:
    """Paniers du compte avec leurs compteurs, dans un ordre stable."""
    return (
        paniers_prives(compte)
        .annotate(
            nb_lignes=Count("lignes_exemplaires"),
            nb_pointes=Count(
                "lignes_exemplaires",
                filter=Q(lignes_exemplaires__pointe=True),
            ),
        )
        .order_by("-modifie_le", "-pk")
    )


def lignes_panier(panier: Panier) -> QuerySet[LigneExemplaire]:
    """Lignes paginables d'un panier avec les relations d'affichage."""
    return (
        LigneExemplaire.objects.filter(panier=panier)
        .select_related(
            "exemplaire__notice",
            "exemplaire__bulletin__notice",
            "exemplaire__site",
            "exemplaire__section",
            "exemplaire__statut",
            "exemplaire__type_document",
        )
        .order_by("-ajoute_le", "-pk")
    )


def compteurs_panier(panier: Panier) -> dict[str, int]:
    """Total et nombre de lignes pointées en une seule agrégation."""
    return LigneExemplaire.objects.filter(panier=panier).aggregate(
        total=Count("pk"),
        pointes=Count("pk", filter=Q(pointe=True)),
    )


@transaction.atomic
def ajouter_exemplaire(
    panier: Panier,
    exemplaire,
    agent,
) -> tuple[LigneExemplaire, bool]:
    """Ajoute un exemplaire au panier, sans doublon.

    Retourne ``(ligne, creee)``. Une ligne déjà présente est laissée intacte
    (pointage et traçabilité conservés).
    """
    if panier.type != TypePanier.EXEMPLAIRES:
        raise ValidationError(
            "Ce panier n'accepte pas de lignes d'exemplaires."
        )
    ligne, creee = LigneExemplaire.objects.get_or_create(
        panier=panier,
        exemplaire=exemplaire,
        defaults={"ajoute_par": agent},
    )
    if creee:
        maintenant = timezone.now()
        Panier.objects.filter(pk=panier.pk).update(modifie_le=maintenant)
        panier.modifie_le = maintenant
    return ligne, creee


def url_retour_sure(request, defaut: str = "") -> str:
    """Retourne l'URL ``next`` locale et sûre, sinon la valeur par défaut."""
    retour = (request.POST.get("next") or request.GET.get("next") or "").strip()
    if retour and url_has_allowed_host_and_scheme(
        retour,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return retour
    return defaut
