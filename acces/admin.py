"""Restreint l'admin Django aux seuls superadministrateurs.

Le drapeau ``is_staff`` (« Structure ») ne doit plus ouvrir l'administration
technique : seuls les comptes actifs ``is_superuser`` y accèdent, y compris
s'ils n'ont pas ``is_staff``. Le formulaire de connexion de l'admin est
aligné sur la même règle.
"""
from django.contrib import admin
from django.contrib.admin.forms import AdminAuthenticationForm
from django.contrib.auth.forms import AuthenticationForm
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _


class AdminAuthenticationFormSuperuser(AdminAuthenticationForm):
    """Formulaire de connexion admin réservé aux comptes superusers."""

    error_messages = {
        **AdminAuthenticationForm.error_messages,
        "invalid_login": _(
            "Veuillez saisir le bon %(username)s et le bon mot de passe pour "
            "un compte superadministrateur. La casse de ces deux champs est "
            "peut-être significative."
        ),
    }

    def confirm_login_allowed(self, user):
        AuthenticationForm.confirm_login_allowed(self, user)
        if not user.is_superuser:
            raise ValidationError(
                self.error_messages["invalid_login"],
                code="invalid_login",
                params={"username": self.username_field.verbose_name},
            )


def _admin_superuser_has_permission(request) -> bool:
    return bool(request.user.is_active and request.user.is_superuser)


admin.site.has_permission = _admin_superuser_has_permission
admin.site.login_form = AdminAuthenticationFormSuperuser
