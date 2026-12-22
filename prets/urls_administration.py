from django.urls import path

from . import views

app_name = "prets_admin"

urlpatterns = [
    path(
        "retards/",
        views.parametres_retards,
        name="parametres",
    ),
]
