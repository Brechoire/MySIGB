from django.urls import path

from . import views

app_name = "periodiques"

urlpatterns = [
    path("circulation/", views.circulation, name="circulation"),
]
