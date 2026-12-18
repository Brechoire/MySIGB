"""Contrôle d'accès aux pages fonctionnelles par groupes."""
from __future__ import annotations

import posixpath
from urllib.parse import unquote, urlsplit

from django.conf import settings
from django.core.exceptions import PermissionDenied

from . import registre


def _est_sous_prefixe(path: str, url: str) -> bool:
    prefixe = urlsplit(url).path.strip("/")
    if not prefixe:
        return False
    chemin = posixpath.normpath(unquote(path))
    return chemin.startswith(f"/{prefixe}/")


def _est_ressource_statique(path: str) -> bool:
    return _est_sous_prefixe(path, settings.STATIC_URL) or _est_sous_prefixe(
        path, settings.MEDIA_URL
    )


class AccesPageMiddleware:
    """Exige la permission de page pour toute vue non exclue.

    Placé après ``ForcePasswordChangeMiddleware`` pour que le changement de
    mot de passe imposé reste prioritaire. Les vues inconnues (non nommées,
    hors exclusion) sont refusées par défaut aux comptes non superusers.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        utilisateur = getattr(request, "user", None)
        if not getattr(utilisateur, "is_authenticated", False):
            return None
        if _est_ressource_statique(request.path):
            return None

        match = getattr(request, "resolver_match", None)
        vue = match.view_name if match is not None else ""
        if registre.est_exclue(vue):
            return None

        if not getattr(utilisateur, "is_active", False):
            raise PermissionDenied
        if utilisateur.is_superuser:
            return None

        page = registre.page_pour_vue(vue)
        if page is None or not utilisateur.has_perm(registre.permission_requise(page)):
            raise PermissionDenied
        return None
