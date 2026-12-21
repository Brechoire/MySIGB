"""Administration des adhérents : consultation seule, superusers uniquement."""
from django.contrib import admin

from .models import (
    Adherent,
    AdhesionGroupe,
    CategorieAdherent,
    CodeStatAdherent,
    GroupeAdherent,
    StatutAdherent,
)


class LectureSeuleAdmin(admin.ModelAdmin):
    """Interdit toute création, modification ou suppression depuis l'admin."""

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Adherent)
class AdherentAdmin(LectureSeuleAdmin):
    list_display = (
        "legacy_empr_id",
        "nom",
        "prenom",
        "code_barres",
        "categorie",
        "statut",
        "site",
    )
    list_filter = ("categorie", "statut", "site")
    search_fields = ("nom", "prenom", "code_barres", "legacy_empr_id")
    # Les coordonnées restent consultables sur la fiche, sans recherche exposée.
    exclude = ("groupes",)
    readonly_fields = (
        "legacy_empr_id",
        "code_barres",
        "identifiant_opac",
        "ancien_numero",
        "date_naissance",
        "lieu_naissance",
        "departement_naissance",
        "sms_actif",
        "mailing_animations",
        "portage_domicile",
        "nom",
        "prenom",
        "categorie",
        "statut",
        "code_stat",
        "site",
        "date_adhesion",
        "date_expiration",
        "date_fin_blocage",
        "date_creation",
        "date_modification",
        "dernier_pret",
        "total_prets",
        "message",
        "langue",
        "adresse1",
        "adresse2",
        "code_postal",
        "ville",
        "pays",
        "mail",
        "tel1",
        "tel2",
        "profession",
        "annee_naissance",
        "sexe",
    )


@admin.register(AdhesionGroupe)
class AdhesionGroupeAdmin(LectureSeuleAdmin):
    list_display = ("adherent", "groupe")
    list_filter = ("groupe",)


@admin.register(CategorieAdherent)
class CategorieAdherentAdmin(LectureSeuleAdmin):
    list_display = ("legacy_id_categ_empr", "libelle", "duree_adhesion")
    search_fields = ("libelle",)


@admin.register(CodeStatAdherent)
class CodeStatAdherentAdmin(LectureSeuleAdmin):
    list_display = ("legacy_idcode", "libelle")
    search_fields = ("libelle",)


@admin.register(StatutAdherent)
class StatutAdherentAdmin(LectureSeuleAdmin):
    list_display = ("legacy_idstatut", "libelle", "allow_loan")
    search_fields = ("libelle",)


@admin.register(GroupeAdherent)
class GroupeAdherentAdmin(LectureSeuleAdmin):
    list_display = ("legacy_id_groupe", "libelle")
    search_fields = ("libelle",)
