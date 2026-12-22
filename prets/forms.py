"""Formulaires de configuration des prêts."""
from django import forms

from .models import ParametresRetards


class ParametresRetardsForm(forms.ModelForm):
    """Réglages d'affichage des retards : seuils et palette accessible."""

    required_css_class = "required"

    class Meta:
        model = ParametresRetards
        fields = (
            "code_couleur_actif",
            "afficher_legende",
            "seuil_niveau_2",
            "seuil_niveau_3",
            "couleur_niveau_1",
            "couleur_niveau_2",
            "couleur_niveau_3",
        )
        widgets = {
            "code_couleur_actif": forms.CheckboxInput(
                attrs={
                    "class": (
                        "mt-1 size-5 shrink-0 rounded border-gray-500 "
                        "text-blue-700 focus:ring-blue-600"
                    )
                }
            ),
            "afficher_legende": forms.CheckboxInput(
                attrs={
                    "class": (
                        "mt-1 size-5 shrink-0 rounded border-gray-500 "
                        "text-blue-700 focus:ring-blue-600"
                    )
                }
            ),
            "seuil_niveau_2": forms.NumberInput(
                attrs={"min": 2, "max": 3650, "step": 1}
            ),
            "seuil_niveau_3": forms.NumberInput(
                attrs={"min": 3, "max": 3650, "step": 1}
            ),
        }
