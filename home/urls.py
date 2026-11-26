from django.urls import path

from . import views

app_name = "home"

urlpatterns = [
    path("", views.index, name="index"),
    path("accessibilite/", views.accessibilite, name="accessibilite"),
    path("administration/", views.administration, name="administration"),
]
