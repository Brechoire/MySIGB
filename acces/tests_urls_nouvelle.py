"""URLconf de test simulant une nouvelle app sans métadonnées d'accès."""
from django.http import HttpResponse
from django.urls import path

app_name = "nouvelle"


def index(request):
    return HttpResponse("nouvelle index")


def detail(request, pk: int):
    return HttpResponse(f"nouvelle detail {pk}")


urlpatterns = [
    path("", index, name="index"),
    path("<int:pk>/", detail, name="detail"),
]
