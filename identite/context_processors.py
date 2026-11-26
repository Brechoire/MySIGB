"""Contexte global : identité affichée du réseau."""
from identite.models import IdentiteReseau


def identite(request):
    return {"identite": IdentiteReseau.charger()}
