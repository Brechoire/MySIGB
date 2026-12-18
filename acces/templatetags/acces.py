"""Filtres de gabarit pour conditionner les liens aux pages autorisées."""
from django import template

from acces.regles import utilisateur_peut_voir_vue

register = template.Library()


@register.filter(name="peut_voir")
def peut_voir(user, view_name):
    """Vrai si l'utilisateur peut ouvrir la vue nommée."""
    return utilisateur_peut_voir_vue(user, view_name)
