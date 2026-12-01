"""Contexte global : dernier plan du suivi pour le pied de page."""
from .services import dernier_nom_plan


def dernier_plan(request):
    nom = dernier_nom_plan()
    if nom is None:
        return {"dernier_plan_suivi": None}
    return {"dernier_plan_suivi": {"nom": nom, "numero": nom[:3]}}
