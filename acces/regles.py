"""Règles d'accès aux pages, partagées par le middleware et la navigation."""
from __future__ import annotations

from collections.abc import Iterable

from . import registre


def est_superuser_actif(user) -> bool:
    """Vrai uniquement pour un superadministrateur connecté et actif."""
    return bool(
        user is not None
        and getattr(user, "is_authenticated", False)
        and getattr(user, "is_active", False)
        and getattr(user, "is_superuser", False)
    )


def utilisateur_peut_voir_vue(user, view_name: str | None) -> bool:
    """Vrai si l'utilisateur peut ouvrir une vue donnée.

    Seul un superuser actif contourne les groupes. Les vues exclues restent
    régies par leurs propres décorateurs ; les vues inconnues sont refusées.
    """
    if (
        user is None
        or not getattr(user, "is_authenticated", False)
        or not getattr(user, "is_active", False)
    ):
        return False
    if user.is_superuser:
        return True
    if registre.est_exclue(view_name):
        return True
    if getattr(user, "pk", None) is None:
        # Utilisateur non enregistré (gabarit rendu hors requête réelle) :
        # aucun groupe ne peut lui avoir accordé de permission.
        return False
    page = registre.page_pour_vue(view_name)
    if page is None:
        return False
    return user.has_perm(registre.permission_requise(page))


def utilisateur_peut_voir_vues(user, vues: Iterable[str]) -> bool:
    """Vrai si au moins une des vues est accessible (même page en principe)."""
    return any(utilisateur_peut_voir_vue(user, vue) for vue in vues)
