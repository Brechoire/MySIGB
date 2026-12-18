"""Contrôles système du registre des pages protégées."""
from django.core.checks import Error, register
from django.core.exceptions import ImproperlyConfigured

from .registre import obtenir_catalogue, vider_cache


@register()
def verifier_registre_acces(app_configs, **kwargs):
    """Signale toute incohérence de déclaration des pages protégées."""
    vider_cache()
    try:
        obtenir_catalogue()
    except ImproperlyConfigured as exc:
        return [
            Error(
                str(exc),
                obj="acces.registre",
                hint="Corrigez le module acces_pages.py ou le URLconf concerné.",
                id="acces.E001",
            )
        ]
    return []
