from django.urls import path

from . import views

app_name = "identite"

urlpatterns = [
    path("personnalisation/", views.personnalisation, name="personnalisation"),
]
