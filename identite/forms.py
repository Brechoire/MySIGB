"""Formulaire d'édition de l'identité du réseau."""
from django import forms
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import UploadedFile
from django.db import transaction
from PIL import Image

from identite.models import IdentiteReseau

TAILLE_MAX_LOGO = 2 * 1024 * 1024
FORMATS_LOGO = {"PNG", "JPEG", "WEBP"}


class IdentiteReseauForm(forms.ModelForm):
    required_css_class = "required"

    supprimer_logo = forms.BooleanField(
        label="Supprimer le logo actuel",
        required=False,
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Le formulaire mute instance.logo pendant la validation : mémoriser
        # le fichier d'origine pour pouvoir le supprimer après remplacement.
        self._ancien_logo = self.instance.logo.name if self.instance.logo else ""

    class Meta:
        model = IdentiteReseau
        fields = ("nom", "accroche", "description", "logo")
        widgets = {
            "logo": forms.FileInput(
                attrs={"accept": "image/png,image/jpeg,image/webp"},
            ),
        }

    def clean_nom(self):
        nom = self.cleaned_data["nom"].strip()
        if not nom:
            raise forms.ValidationError("Le nom du réseau est obligatoire.")
        return nom

    def clean_logo(self):
        logo = self.cleaned_data.get("logo")
        if not isinstance(logo, UploadedFile):
            return logo

        if logo.size > TAILLE_MAX_LOGO:
            raise forms.ValidationError("Le logo ne doit pas dépasser 2 Mo.")

        try:
            image = Image.open(logo)
            format_image = image.format
            image.verify()
        except Exception as exc:
            raise forms.ValidationError(
                "Le fichier doit être une image PNG, JPEG ou WebP."
            ) from exc
        finally:
            logo.seek(0)

        if format_image not in FORMATS_LOGO:
            raise forms.ValidationError(
                "Le logo doit être au format PNG, JPEG ou WebP."
            )
        return logo

    def save(self, commit=True):
        ancien_logo = self._ancien_logo
        nouveau_logo = self.cleaned_data.get("logo")
        instance = super().save(commit=False)

        if self.cleaned_data.get("supprimer_logo") and not isinstance(
            nouveau_logo, UploadedFile
        ):
            if instance.logo:
                instance.logo.delete(save=False)
            instance.logo = ""

        if commit:
            instance.save()
            if ancien_logo and ancien_logo != instance.logo.name:
                transaction.on_commit(
                    lambda: default_storage.delete(ancien_logo)
                )

        return instance
