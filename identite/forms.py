"""Formulaire d'édition de l'identité du réseau."""
from django import forms

from identite.models import IdentiteReseau


class IdentiteReseauForm(forms.ModelForm):
    class Meta:
        model = IdentiteReseau
        fields = ("nom", "accroche", "description")

    def clean_nom(self):
        nom = self.cleaned_data["nom"].strip()
        if not nom:
            raise forms.ValidationError("Le nom du réseau est obligatoire.")
        return nom
