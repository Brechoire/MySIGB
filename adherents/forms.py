"""Formulaires de modification locale des fiches adhérents."""
from django import forms
from django.utils import timezone

from .models import Adherent


class ModifierAdherentForm(forms.ModelForm):
    """Modification des informations d'identité, de contact et d'adhésion."""

    required_css_class = "required"

    class Meta:
        model = Adherent
        fields = (
            "nom",
            "prenom",
            "code_barres",
            "ancien_numero",
            "date_naissance",
            "lieu_naissance",
            "departement_naissance",
            "annee_naissance",
            "adresse1",
            "adresse2",
            "code_postal",
            "ville",
            "pays",
            "mail",
            "tel1",
            "tel2",
            "profession",
            "categorie",
            "statut",
            "code_stat",
            "site",
            "date_adhesion",
            "date_expiration",
            "date_fin_blocage",
            "langue",
            "sms_actif",
            "mailing_animations",
            "portage_domicile",
            "message",
        )
        labels = {
            "nom": "Nom",
            "prenom": "Prénom",
            "code_barres": "Code-barres",
        }
        help_texts = {
            "nom": "",
            "prenom": "",
            "code_barres": "Code-barres de la carte de l'adhérent.",
            "ancien_numero": "Ancien identifiant de lecteur, si connu.",
            "annee_naissance": "Année seule si la date exacte est inconnue.",
            "mail": "Utilisée pour l'envoi du code temporaire OPAC.",
            "categorie": "",
            "statut": "",
            "code_stat": "",
            "site": "Localisation de l'adhérent dans le réseau.",
            "sms_actif": "",
            "mailing_animations": "",
            "portage_domicile": "",
            "langue": "Code langue sur deux lettres (par exemple fr).",
        }
        widgets = {
            "date_naissance": forms.DateInput(
                format="%Y-%m-%d", attrs={"type": "date"}
            ),
            "date_adhesion": forms.DateInput(
                format="%Y-%m-%d", attrs={"type": "date"}
            ),
            "date_expiration": forms.DateInput(
                format="%Y-%m-%d", attrs={"type": "date"}
            ),
            "date_fin_blocage": forms.DateInput(
                format="%Y-%m-%d", attrs={"type": "date"}
            ),
            "message": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for nom in ("categorie", "statut", "code_stat", "site"):
            self.fields[nom].empty_label = "Non renseigné"

    def save(self, commit=True):
        adherent = super().save(commit=False)
        if not adherent._state.adding and not self.has_changed():
            return adherent
        adherent.date_modification = timezone.localdate()
        if commit:
            if adherent._state.adding:
                adherent.save()
            else:
                adherent.save(update_fields=[*self.changed_data, "date_modification"])
        return adherent
