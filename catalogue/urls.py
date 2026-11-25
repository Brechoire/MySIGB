from django.urls import path

from . import views

app_name = "catalogue"

urlpatterns = [
    path("", views.index, name="index"),
    path("exemplaires/", views.exemplaires, name="exemplaires"),
    path("<int:notice_id>/", views.notice_detail, name="notice_detail"),
]
