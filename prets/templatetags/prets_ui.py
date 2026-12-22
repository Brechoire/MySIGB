"""Tags de gabarit des prêts : synthèse des retards pour la sidebar."""
from django import template

from prets.services import site_impose_pour, statistiques_retards

register = template.Library()


@register.simple_tag
def stats_retards(compte=None):
    """Chiffres des prêts en retard, limités au site du compte si applicable."""
    return statistiques_retards(site_id=site_impose_pour(compte))


@register.filter
def localisation_restreinte(compte):
    """Vrai si les retards du compte sont limités à sa localisation."""
    return site_impose_pour(compte) is not None
