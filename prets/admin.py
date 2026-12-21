"""Administration des prêts : consultation seule, superusers uniquement."""
from django.contrib import admin

from .models import Pret, PretArchive


class LectureSeuleAdmin(admin.ModelAdmin):
    """Interdit toute création, modification ou suppression depuis l'admin."""

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Pret)
class PretAdmin(LectureSeuleAdmin):
    list_display = (
        "legacy_idexpl",
        "adherent",
        "exemplaire",
        "date_pret",
        "date_retour_prevue",
        "niveau_relance",
        "nb_prolongations",
    )
    list_select_related = ("adherent", "exemplaire")
    search_fields = (
        "legacy_idexpl",
        "legacy_idempr",
        "adherent__nom",
        "adherent__prenom",
    )


@admin.register(PretArchive)
class PretArchiveAdmin(LectureSeuleAdmin):
    list_display = (
        "legacy_arc_id",
        "date_debut",
        "date_fin",
        "adherent",
        "legacy_idexpl",
        "nb_prolongations",
    )
    list_select_related = ("adherent",)
    search_fields = ("legacy_arc_id", "legacy_idempr", "legacy_idexpl")
