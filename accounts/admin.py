"""Administration des comptes.

Le changement de mot de passe réactive le forçage via le signal ``pre_save``
de ``Compte`` (voir ``accounts/models.py``), y compris la page dédiée de
réinitialisation de l'admin Django.
"""
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from accounts.models import Compte, Preferences


class PreferencesInline(admin.StackedInline):
    """Préférences modifiables depuis la fiche du compte."""

    model = Preferences
    can_delete = False
    verbose_name = "préférences"
    verbose_name_plural = "préférences"


@admin.register(Compte)
class CompteAdmin(UserAdmin):
    """Gestion des comptes de connexion (création, réinitialisation)."""

    fieldsets = UserAdmin.fieldsets + (
        ("Localisation", {"fields": ("site",)}),
        (
            "Reprise PMB",
            {"fields": ("legacy_userid", "legacy_rights", "langue", "force_password_change")},
        ),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("Localisation", {"fields": ("site",)}),
    )
    list_display = UserAdmin.list_display + ("site",)
    list_select_related = ("site",)
    inlines = [PreferencesInline]
