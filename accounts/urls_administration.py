from django.urls import path

from . import views

app_name = "accounts_admin"

urlpatterns = [
    path(
        "localisations-comptes/",
        views.localisations_comptes,
        name="localisations",
    ),
]
