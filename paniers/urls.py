from django.urls import path

from . import views

app_name = "paniers"

urlpatterns = [
    path("", views.index, name="index"),
    path("nouveau/", views.creer, name="creer"),
    path("ajouter/", views.ajouter_exemplaire, name="ajouter_exemplaire"),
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
]
