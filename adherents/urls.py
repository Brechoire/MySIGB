from django.urls import path

from . import opac, views

app_name = "adherents"

urlpatterns = [
    path("", views.index, name="index"),
    path("suggestions/", views.suggestions, name="suggestions"),
    path("mediatheques/", views.mediatheques, name="mediatheques"),
    path("opac/activation/", opac.activation, name="activation"),
    path("<int:empr_id>/opac/", opac.gerer_opac, name="gerer_opac"),
    path("<int:empr_id>/modifier/", views.modifier, name="modifier"),
    path("<int:empr_id>/", views.detail, name="detail"),
]
