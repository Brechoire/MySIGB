"""URLconf de test : routes supplémentaires ajoutées au projet réel."""
from django.http import HttpResponse
from django.urls import include, path

from app.urls import urlpatterns as urlpatterns_projet


def technique(request):
    return HttpResponse("technique")


def sans_nom(request):
    return HttpResponse("sans nom")


urlpatterns = [
    path("nouvelle/", include("acces.tests_urls_nouvelle")),
    path("technique/", technique, name="technique"),
    path("sans-nom/", sans_nom),
    *urlpatterns_projet,
]
