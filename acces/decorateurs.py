"""Décorateurs d'accès partagés."""
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

from .regles import est_superuser_actif


def superuser_requis(vue):
    """Réserve une vue aux superusers actifs.

    Les anonymes sont redirigés vers la connexion ; un compte authentifié
    non-superuser reçoit un 403.
    """

    @wraps(vue)
    @login_required
    def enveloppe(request, *args, **kwargs):
        if not est_superuser_actif(request.user):
            raise PermissionDenied
        return vue(request, *args, **kwargs)

    return enveloppe
