"""Formulaires des paniers privés d'exemplaires."""
from django import forms

from .models import Panier
from .services import paniers_prives


class PanierForm(forms.ModelForm):
    """Création ou modification du nom et du commentaire d'un panier."""

    required_css_class = "required"

    class Meta:
        model = Panier
        fields = ("nom", "commentaire")
        labels = {
            "nom": "Nom du panier",
            "commentaire": "Commentaire",
        }
        help_texts = {
            "nom": "Un nom court pour reconnaître le panier.",
            "commentaire": "Facultatif : précisez l'usage prévu ou le contexte.",
        }
        widgets = {
            "nom": forms.TextInput(attrs={"autocomplete": "off"}),
            "commentaire": forms.Textarea(attrs={"rows": 4}),
        }


class AjouterExemplaireForm(forms.Form):
    """Choix d'un panier privé compatible pour ajouter un exemplaire."""

    required_css_class = "required"
    panier = forms.ModelChoiceField(
        queryset=Panier.objects.none(),
        label="Choisir un panier",
        widget=forms.RadioSelect,
        error_messages={
            "required": "Choisissez un panier de destination.",
            "invalid_choice": "Choisissez un panier de destination.",
        },
    )

    def __init__(self, *args, compte, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["panier"].queryset = paniers_prives(compte).order_by(
            "-modifie_le", "-pk"
        )
