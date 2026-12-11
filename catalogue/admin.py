"""Administration du catalogue (corrections manuelles, lecture habituelle)."""
from django.contrib import admin

from .models import (
    Auteur,
    Bulletin,
    Categorie,
    CodeStat,
    Collection,
    Editeur,
    Exemplaire,
    Notice,
    NoticeCategorie,
    Responsabilite,
    Section,
    Serie,
    Site,
    SousCollection,
    StatutExemplaire,
    TypeDocument,
)


@admin.register(Notice)
class NoticeAdmin(admin.ModelAdmin):
    list_display = ("legacy_notice_id", "titre", "annee", "typdoc", "code")
    list_filter = ("typdoc", "niveau_biblio")
    search_fields = ("titre", "code", "legacy_notice_id")


@admin.register(Exemplaire)
class ExemplaireAdmin(admin.ModelAdmin):
    list_display = ("legacy_expl_id", "code_barres", "cote", "notice", "site", "statut")
    list_filter = ("site", "section", "statut", "type_document")
    list_select_related = ("notice", "site", "statut", "section", "type_document")
    search_fields = ("code_barres", "cote", "legacy_expl_id")


@admin.register(Auteur)
class AuteurAdmin(admin.ModelAdmin):
    list_display = ("legacy_author_id", "nom", "type_auteur")
    search_fields = ("nom", "legacy_author_id")


@admin.register(Bulletin)
class BulletinAdmin(admin.ModelAdmin):
    list_display = ("legacy_bulletin_id", "numero", "date", "notice")
    search_fields = ("numero", "code_barres", "titre")


@admin.register(Responsabilite)
class ResponsabiliteAdmin(admin.ModelAdmin):
    list_display = ("notice", "auteur", "fonction", "ordre")
    search_fields = ("notice__titre", "auteur__nom")


@admin.register(NoticeCategorie)
class NoticeCategorieAdmin(admin.ModelAdmin):
    list_display = ("notice", "categorie", "num_vedette")
    search_fields = ("notice__titre", "categorie__libelle")


for modele in (
    Site, Section, StatutExemplaire, TypeDocument, CodeStat, Editeur,
    Collection, SousCollection, Serie, Categorie,
):
    admin.site.register(modele)
