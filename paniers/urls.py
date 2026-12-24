from django.urls import path

from . import views

app_name = "paniers"

urlpatterns = [
    path("", views.index, name="index"),
    path("nouveau/", views.creer, name="creer"),
    path("ajouter/", views.ajouter_exemplaire, name="ajouter_exemplaire"),
    path("pointer/", views.pointer_exemplaire, name="pointer_exemplaire"),
    path("<int:panier_id>/", views.detail, name="detail"),
    path("<int:panier_id>/modifier/", views.modifier, name="modifier"),
    path("<int:panier_id>/supprimer/", views.supprimer, name="supprimer"),
    path("<int:panier_id>/partages/", views.partages, name="partages"),
    path(
        "<int:panier_id>/partages/ajouter/",
        views.ajouter_partage,
        name="ajouter_partage",
    ),
    path(
        "<int:panier_id>/partages/<int:partage_id>/modifier/",
        views.modifier_partage,
        name="modifier_partage",
    ),
    path(
        "<int:panier_id>/partages/<int:partage_id>/supprimer/",
        views.supprimer_partage,
        name="supprimer_partage",
    ),
    path(
        "<int:panier_id>/scanner/pointer/",
        views.pointer_scan,
        name="pointer_scan",
    ),
    path(
        "<int:panier_id>/scanner/ajouter/",
        views.ajouter_scan,
        name="ajouter_scan",
    ),
    path(
        "<int:panier_id>/lignes/pointer/",
        views.pointer_lignes,
        name="pointer_lignes",
    ),
    path(
        "<int:panier_id>/lignes/depointer/",
        views.depointer_lignes,
        name="depointer_lignes",
    ),
    path(
        "<int:panier_id>/lignes/retirer/",
        views.retirer_lignes,
        name="retirer_lignes",
    ),
    path(
        "<int:panier_id>/lignes/deplacer/",
        views.deplacer_lignes,
        name="deplacer_lignes",
    ),
    path(
        "<int:panier_id>/lignes/pointer-non-pointes/",
        views.pointer_non_pointes,
        name="pointer_non_pointes",
    ),
    path(
        "<int:panier_id>/selection/",
        views.selection_enregistrer,
        name="selection_enregistrer",
    ),
    path(
        "<int:panier_id>/selection/effacer/",
        views.selection_effacer,
        name="selection_effacer",
    ),
    path(
        "<int:panier_id>/pointages/reinitialiser/",
        views.reinitialiser_pointages,
        name="reinitialiser_pointages",
    ),
    path("<int:panier_id>/vider/", views.vider_panier, name="vider"),
]
