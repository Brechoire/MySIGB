"""Services des paniers : accès par rôle, compteurs, partages et ajout."""
from __future__ import annotations

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import (
    Case,
    CharField,
    Count,
    IntegerField,
    OuterRef,
    Q,
    QuerySet,
    Subquery,
    Value,
    When,
)
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme

from catalogue.models import Exemplaire

from .models import (
    LigneExemplaire,
    Panier,
    PartagePanier,
    RolePanier,
    TypePanier,
)

PAR_PAGE = 20
LIGNES_PAR_PAGE = 20
PERMISSION_INTERSITES = "paniers.modifier_exemplaires_intersites"

RANGS_ROLES = {
    RolePanier.LECTEUR.value: 1,
    RolePanier.CONTRIBUTEUR.value: 2,
    RolePanier.GESTIONNAIRE.value: 3,
    RolePanier.PROPRIETAIRE.value: 4,
}


def _rang_role(role: str | None) -> int:
    if role is None:
        return 0
    return RANGS_ROLES.get(str(role), 0)


def role_suffisant(role: str | None, minimum: str) -> bool:
    """Vrai si le rôle effectif atteint le niveau minimum demandé."""
    return _rang_role(role) >= _rang_role(minimum)


def roles_au_moins(minimum: str) -> tuple[str, ...]:
    """Rôles dont le rang est supérieur ou égal au minimum."""
    seuil = _rang_role(minimum)
    return tuple(
        role for role, rang in RANGS_ROLES.items() if rang >= seuil and seuil > 0
    )


def _compte_actif(compte) -> bool:
    return bool(
        compte is not None
        and getattr(compte, "is_authenticated", False)
        and getattr(compte, "is_active", False)
        and getattr(compte, "pk", None) is not None
    )


def _q_cible_pour(compte) -> Q:
    """Partages dont le compte, ses groupes ou son site sont destinataires."""
    filtre = Q(compte=compte) | Q(groupe__in=compte.groups.all())
    site_id = getattr(compte, "site_id", None)
    if site_id is not None:
        filtre |= Q(site_id=site_id)
    return filtre


def _expression_rang_role():
    return Case(
        *[
            When(role=role, then=Value(rang))
            for role, rang in RANGS_ROLES.items()
        ],
        default=Value(0),
        output_field=IntegerField(),
    )


def _sous_requete_role(compte):
    partages = (
        PartagePanier.objects.filter(panier=OuterRef("pk"))
        .filter(_q_cible_pour(compte))
        .annotate(rang_role=_expression_rang_role())
        .order_by("-rang_role")
        .values("role")[:1]
    )
    return Subquery(partages, output_field=CharField())


def paniers_prives(compte) -> QuerySet[Panier]:
    """Paniers d'exemplaires appartenant strictement au compte donné."""
    return Panier.objects.filter(
        proprietaire=compte,
        type=TypePanier.EXEMPLAIRES,
    )


def paniers_accessibles(
    compte,
    role_minimum: str | None = None,
) -> QuerySet[Panier]:
    """Paniers du compte et paniers partagés, annotés du rôle effectif.

    Le rôle est calculé en SQL à chaque requête, sans cache : propriétaire,
    puis partage direct, de groupe ou de site le plus élevé.
    """
    if not _compte_actif(compte):
        return Panier.objects.none()
    role_effectif_expr = Case(
        When(
            proprietaire_id=compte.pk,
            then=Value(RolePanier.PROPRIETAIRE.value),
        ),
        default=_sous_requete_role(compte),
        output_field=CharField(),
    )
    paniers = (
        Panier.objects.select_related("proprietaire")
        .filter(type=TypePanier.EXEMPLAIRES)
        .annotate(role_effectif=role_effectif_expr)
        .filter(role_effectif__isnull=False)
    )
    if role_minimum is not None:
        paniers = paniers.filter(role_effectif__in=roles_au_moins(role_minimum))
    return paniers


def paniers_ajoutables(compte) -> QuerySet[Panier]:
    """Paniers où le compte peut ajouter ou retirer des exemplaires."""
    return paniers_accessibles(compte, RolePanier.CONTRIBUTEUR)


def paniers_modifiables(compte) -> QuerySet[Panier]:
    """Paniers dont le compte peut modifier le nom et le commentaire."""
    return paniers_accessibles(compte, RolePanier.GESTIONNAIRE)


def paniers_supprimables(compte) -> QuerySet[Panier]:
    """Paniers que le compte peut supprimer ou dont il gère les partages."""
    return paniers_accessibles(compte, RolePanier.PROPRIETAIRE)


def role_effectif(panier: Panier, compte) -> str | None:
    """Rôle le plus élevé du compte sur un panier, ou ``None``."""
    if not _compte_actif(compte):
        return None
    if panier.proprietaire_id == compte.pk:
        return RolePanier.PROPRIETAIRE.value
    return (
        PartagePanier.objects.filter(panier=panier)
        .filter(_q_cible_pour(compte))
        .annotate(rang_role=_expression_rang_role())
        .order_by("-rang_role")
        .values_list("role", flat=True)
        .first()
    )


def partages_panier(panier: Panier) -> QuerySet[PartagePanier]:
    """Partages d'un panier avec leurs cibles préchargées."""
    return PartagePanier.objects.filter(panier=panier).select_related(
        "compte", "groupe", "site"
    ).order_by("pk")


def partages_tries_panier(panier: Panier) -> list[PartagePanier]:
    """Partages triés par type de destinataire puis libellé lisible."""
    partages = list(partages_panier(panier))
    partages.sort(
        key=lambda partage: (
            partage.type_cible_libelle.casefold(),
            partage.libelle_cible.casefold(),
            partage.pk,
        )
    )
    return partages


def _toucher_panier(panier: Panier) -> None:
    maintenant = timezone.now()
    Panier.objects.filter(pk=panier.pk).update(modifie_le=maintenant)
    panier.modifie_le = maintenant


@transaction.atomic
def ajouter_partage(
    panier: Panier,
    role: str,
    *,
    compte=None,
    groupe=None,
    site=None,
) -> PartagePanier:
    """Crée un partage unique après validation complète."""
    partage = PartagePanier(
        panier=panier,
        role=role,
        compte=compte,
        groupe=groupe,
        site=site,
    )
    partage.full_clean()
    partage.save()
    _toucher_panier(panier)
    return partage


@transaction.atomic
def modifier_role_partage(
    partage: PartagePanier,
    role: str,
) -> PartagePanier:
    """Change le rôle d'un partage et met à jour le panier."""
    partage.role = role
    partage.full_clean()
    partage.save()
    _toucher_panier(partage.panier)
    return partage


@transaction.atomic
def supprimer_partage(partage: PartagePanier) -> None:
    """Retire un partage et met à jour la date du panier."""
    panier = partage.panier
    partage.delete()
    _toucher_panier(panier)


def liste_paniers(compte) -> QuerySet[Panier]:
    """Paniers accessibles avec leurs compteurs, dans un ordre stable."""
    return (
        paniers_accessibles(compte)
        .annotate(
            nb_lignes=Count("lignes_exemplaires"),
            nb_pointes=Count(
                "lignes_exemplaires",
                filter=Q(lignes_exemplaires__pointe=True),
            ),
        )
        .order_by("-modifie_le", "-pk")
    )


def lignes_panier(
    panier: Panier,
    recherche: str = "",
    etat: str = "",
) -> QuerySet[LigneExemplaire]:
    """Lignes paginables d'un panier, filtrables par texte et pointage."""
    lignes = LigneExemplaire.objects.filter(panier=panier).select_related(
        "exemplaire__notice",
        "exemplaire__bulletin__notice",
        "exemplaire__site",
        "exemplaire__section",
        "exemplaire__statut",
        "exemplaire__type_document",
    )
    if recherche:
        lignes = lignes.filter(
            Q(exemplaire__code_barres__icontains=recherche)
            | Q(exemplaire__cote__icontains=recherche)
            | Q(exemplaire__notice__titre__icontains=recherche)
            | Q(exemplaire__bulletin__notice__titre__icontains=recherche)
            | Q(exemplaire__bulletin__titre__icontains=recherche)
        )
    if etat == "pointes":
        lignes = lignes.filter(pointe=True)
    elif etat == "non_pointes":
        lignes = lignes.filter(pointe=False)
    return lignes.order_by("-ajoute_le", "-pk")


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


def _ids_valides(ids) -> set[int]:
    resultat: set[int] = set()
    for valeur in ids:
        try:
            identifiant = int(valeur)
        except (TypeError, ValueError):
            continue
        if identifiant > 0:
            resultat.add(identifiant)
    return resultat


@transaction.atomic
def pointer_ligne(ligne: LigneExemplaire, agent) -> bool:
    """Pointe une ligne si elle ne l'est pas déjà (idempotent et atomique)."""
    maintenant = timezone.now()
    nb = LigneExemplaire.objects.filter(pk=ligne.pk, pointe=False).update(
        pointe=True,
        pointe_par=agent,
        pointe_le=maintenant,
    )
    if nb:
        _toucher_panier(ligne.panier)
        ligne.pointe = True
        ligne.pointe_par = agent
        ligne.pointe_par_id = agent.pk
        ligne.pointe_le = maintenant
    return bool(nb)


@transaction.atomic
def depointer_ligne(ligne: LigneExemplaire) -> bool:
    """Dépointe une ligne si elle était pointée (idempotent et atomique)."""
    nb = LigneExemplaire.objects.filter(pk=ligne.pk, pointe=True).update(
        pointe=False,
        pointe_par=None,
        pointe_le=None,
    )
    if nb:
        _toucher_panier(ligne.panier)
        ligne.pointe = False
        ligne.pointe_par = None
        ligne.pointe_par_id = None
        ligne.pointe_le = None
    return bool(nb)


@transaction.atomic
def pointer_lignes(panier: Panier, ids, agent) -> int:
    """Pointe les lignes sélectionnées du panier, sans écraser les pointées."""
    ids_valides = _ids_valides(ids)
    if not ids_valides:
        return 0
    maintenant = timezone.now()
    nb = LigneExemplaire.objects.filter(
        panier=panier,
        pk__in=ids_valides,
        pointe=False,
    ).update(
        pointe=True,
        pointe_par=agent,
        pointe_le=maintenant,
    )
    if nb:
        _toucher_panier(panier)
    return nb


@transaction.atomic
def depointer_lignes(panier: Panier, ids) -> int:
    """Dépointe les lignes sélectionnées du panier."""
    ids_valides = _ids_valides(ids)
    if not ids_valides:
        return 0
    nb = LigneExemplaire.objects.filter(
        panier=panier,
        pk__in=ids_valides,
        pointe=True,
    ).update(pointe=False, pointe_par=None, pointe_le=None)
    if nb:
        _toucher_panier(panier)
    return nb


@transaction.atomic
def pointer_non_pointes(panier: Panier, agent) -> int:
    """Pointe toutes les lignes encore non pointées du panier."""
    maintenant = timezone.now()
    nb = LigneExemplaire.objects.filter(
        panier=panier,
        pointe=False,
    ).update(pointe=True, pointe_par=agent, pointe_le=maintenant)
    if nb:
        _toucher_panier(panier)
    return nb


@transaction.atomic
def retirer_lignes(panier: Panier, ids) -> int:
    """Retire des lignes du panier sans toucher aux exemplaires."""
    ids_valides = _ids_valides(ids)
    if not ids_valides:
        return 0
    nb, _details = LigneExemplaire.objects.filter(
        panier=panier,
        pk__in=ids_valides,
    ).delete()
    if nb:
        _toucher_panier(panier)
    return nb


@transaction.atomic
def reinitialiser_pointages(panier: Panier) -> int:
    """Dépointe toutes les lignes du panier."""
    nb = LigneExemplaire.objects.filter(panier=panier, pointe=True).update(
        pointe=False,
        pointe_par=None,
        pointe_le=None,
    )
    if nb:
        _toucher_panier(panier)
    return nb


@transaction.atomic
def vider_panier(panier: Panier) -> int:
    """Vide le panier de ses lignes, sans supprimer le panier."""
    nb, _details = LigneExemplaire.objects.filter(panier=panier).delete()
    if nb:
        _toucher_panier(panier)
    return nb


@transaction.atomic
def deplacer_lignes(
    panier: Panier,
    destination: Panier,
    ids,
) -> tuple[int, int]:
    """Déplace des lignes vers un panier compatible.

    Retourne ``(deplaces, conflits)``. Un conflit est une ligne dont
    l'exemplaire est déjà présent dans le panier de destination ; elle reste
    dans le panier source.
    """
    if panier.pk == destination.pk:
        raise ValidationError(
            "Le panier de destination doit être différent du panier source."
        )
    if (
        panier.type != TypePanier.EXEMPLAIRES
        or destination.type != TypePanier.EXEMPLAIRES
    ):
        raise ValidationError("Les paniers ne sont pas compatibles.")
    ids_valides = _ids_valides(ids)
    if not ids_valides:
        return 0, 0
    lignes = list(
        LigneExemplaire.objects.filter(
            panier=panier,
            pk__in=ids_valides,
        ).only("pk", "exemplaire_id")
    )
    if not lignes:
        return 0, 0
    exemplaires_ids = {ligne.exemplaire_id for ligne in lignes}
    conflits = set(
        LigneExemplaire.objects.filter(
            panier=destination,
            exemplaire_id__in=exemplaires_ids,
        ).values_list("exemplaire_id", flat=True)
    )
    a_deplacer = [
        ligne.pk for ligne in lignes if ligne.exemplaire_id not in conflits
    ]
    if not a_deplacer:
        return 0, len(conflits)
    nb_deplaces = LigneExemplaire.objects.filter(
        panier=panier,
        pk__in=a_deplacer,
    ).update(panier=destination)
    _toucher_panier(panier)
    _toucher_panier(destination)
    return nb_deplaces, len(conflits)


def pointer_par_scan(
    panier: Panier,
    code_barres: str,
    agent,
) -> tuple[str, LigneExemplaire | None]:
    """Pointe la ligne du panier correspondant au code, sans jamais ajouter.

    Statuts : ``pointe``, ``deja_pointe``, ``introuvable`` ou ``ambigu``.
    """
    code = (code_barres or "").strip()
    if not code:
        return "introuvable", None
    lignes = list(
        LigneExemplaire.objects.filter(
            panier=panier,
            exemplaire__code_barres=code,
        ).select_related("exemplaire")[:2]
    )
    if not lignes:
        return "introuvable", None
    if len(lignes) > 1:
        return "ambigu", None
    ligne = lignes[0]
    ligne.panier = panier
    if ligne.pointe:
        return "deja_pointe", ligne
    pointe = pointer_ligne(ligne, agent)
    return ("pointe" if pointe else "deja_pointe"), ligne


def ajouter_par_scan(
    panier: Panier,
    code_barres: str,
    agent,
) -> tuple[str, LigneExemplaire | None]:
    """Ajoute au panier l'exemplaire correspondant au code, non pointé.

    Statuts : ``ajoute``, ``deja_present``, ``introuvable`` ou ``ambigu``.
    """
    code = (code_barres or "").strip()
    if not code:
        return "introuvable", None
    exemplaires = list(Exemplaire.objects.filter(code_barres=code)[:2])
    if not exemplaires:
        return "introuvable", None
    if len(exemplaires) > 1:
        return "ambigu", None
    ligne, creee = ajouter_exemplaire(panier, exemplaires[0], agent)
    return ("ajoute" if creee else "deja_present"), ligne


def paniers_contenant_exemplaire(
    compte,
    exemplaire: Exemplaire,
    role_minimum: str = RolePanier.CONTRIBUTEUR,
) -> QuerySet[Panier]:
    """Paniers accessibles contenant déjà l'exemplaire, au rôle minimum."""
    return (
        paniers_accessibles(compte, role_minimum)
        .filter(lignes_exemplaires__exemplaire=exemplaire)
        .distinct()
    )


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
