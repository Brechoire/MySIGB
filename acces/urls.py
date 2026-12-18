from django.urls import path

from . import views

app_name = "acces"

urlpatterns = [
    path("groupes/", views.groupes, name="groupes"),
    path("groupes/nouveau/", views.groupe_creer, name="groupe_creer"),
    path("groupes/<int:pk>/", views.groupe_detail, name="groupe_detail"),
    path(
        "groupes/<int:pk>/modifier/",
        views.groupe_modifier,
        name="groupe_modifier",
    ),
    path(
        "groupes/<int:pk>/supprimer/",
        views.groupe_supprimer,
        name="groupe_supprimer",
    ),
]
