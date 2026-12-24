from django.urls import path

from . import views

app_name = "prets"

urlpatterns = [
    path("", views.index, name="index"),
    path("retards/", views.retards, name="retards"),
    path(
        "adherents/<int:empr_id>/historique/",
        views.historique,
        name="historique",
    ),
    path("adherents/<int:empr_id>/", views.adherent_detail, name="adherent"),
]
