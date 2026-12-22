"""Administration des périodiques (superusers uniquement).

Permet la saisie initiale des abonnements, listes, destinataires et
inscriptions d'exemplaires en attendant les écrans de configuration dédiés.
"""
from django.contrib import admin

from .models import (
    Abonnement,
    DestinataireCirculation,
    EtapeCirculation,
    ExemplaireCirculation,
    ListeCirculation,
)


class DestinataireCirculationInline(admin.TabularInline):
    model = DestinataireCirculation
    extra = 0
    autocomplete_fields = ("adherent",)
    fields = ("adherent", "ordre", "duree_consultation")


@admin.register(Abonnement)
class AbonnementAdmin(admin.ModelAdmin):
    list_display = ("nom", "periodique", "site", "date_debut", "date_fin", "actif")
    list_filter = ("actif", "site")
    search_fields = ("nom", "periodique__titre", "legacy_abt_id")
    list_select_related = ("periodique", "site")
    autocomplete_fields = ("periodique",)
    readonly_fields = ("legacy_abt_id",)


@admin.register(ListeCirculation)
class ListeCirculationAdmin(admin.ModelAdmin):
    list_display = (
        "abonnement",
        "type_circulation",
        "sans_retour",
        "pointage_obligatoire",
        "duree_consultation",
    )
    list_filter = ("type_circulation", "sans_retour", "abonnement__site")
    search_fields = ("abonnement__nom", "legacy_serialcirc_id")
    list_select_related = ("abonnement", "abonnement__site")
    inlines = (DestinataireCirculationInline,)
    readonly_fields = ("legacy_serialcirc_id",)


class EtapeCirculationInline(admin.TabularInline):
    model = EtapeCirculation
    extra = 0
    can_delete = False
    readonly_fields = (
        "legacy_serialcirc_circ_id",
        "destinataire",
        "ordre",
        "date_prevue",
        "date_pointage",
    )
    fields = readonly_fields
    ordering = ("ordre", "pk")

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(ExemplaireCirculation)
class ExemplaireCirculationAdmin(admin.ModelAdmin):
    list_display = (
        "exemplaire",
        "liste",
        "etat",
        "date_debut",
        "date_bulletinage",
    )
    list_filter = ("etat", "liste__abonnement__site", "liste__sans_retour")
    search_fields = ("exemplaire__code_barres", "legacy_serialcirc_expl_id")
    list_select_related = (
        "exemplaire",
        "exemplaire__site",
        "liste",
        "liste__abonnement",
    )
    autocomplete_fields = ("exemplaire",)
    inlines = (EtapeCirculationInline,)
    readonly_fields = ("legacy_serialcirc_expl_id", "cree_le", "modifie_le")

    def has_delete_permission(self, request, obj=None):
        return True
