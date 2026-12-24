from django.urls import path

from . import views

app_name = "paniers_admin"

urlpatterns = [
    path(
        "paniers-pmb/",
        views.paniers_pmb_en_attente,
        name="en_attente",
    ),
    path(
        "paniers-pmb/<int:pk>/",
        views.valider_panier_pmb,
        name="valider",
    ),
]
