"""Formulaires de comptes."""
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm


class ConnexionForm(AuthenticationForm):
    """Formulaire de connexion avec les champs obligatoires signalés."""

    required_css_class = "required"


class MotDePasseChangeForm(PasswordChangeForm):
    """Changement de mot de passe qui refuse de réutiliser l'ancien.

    Le changement forcé après import ou réinitialisation admin n'a de sens
    que si le nouveau secret est réellement différent de celui que
    l'administrateur connaît déjà.
    """

    required_css_class = "required"

    def clean(self):
        donnees = super().clean()
        ancien = donnees.get("old_password")
        nouveau = donnees.get("new_password1")
        if ancien and nouveau and ancien == nouveau:
            self.add_error(
                "new_password1",
                "Le nouveau mot de passe doit être différent de l'ancien.",
            )
        return donnees
