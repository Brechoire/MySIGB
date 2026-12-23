from django.urls import path

from . import views

app_name = "catalogue"

urlpatterns = [
    path("", views.index, name="index"),
    path("suggestions/", views.suggestions, name="suggestions"),
    path("exemplaires/", views.exemplaires, name="exemplaires"),
    path("periodiques/", views.periodiques, name="periodiques"),
    path(
        "periodiques/suggestions/",
        views.periodiques_suggestions,
        name="periodiques_suggestions",
    ),
    path("auteurs/<int:auteur_id>/", views.auteur_detail, name="auteur_detail"),
    path(
        "<int:notice_id>/modifier/",
        views.notice_modifier,
        name="notice_modifier",
    ),
    path("<int:notice_id>/", views.notice_detail, name="notice_detail"),
]
