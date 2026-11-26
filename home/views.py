from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import render
from django.http import HttpResponse

from accounts.models import Compte


def index(request):
    """Page d'accueil : présentation + annuaire des comptes enregistrés."""
    comptes = list(Compte.objects.order_by("username"))
    stats = {
        "total": len(comptes),
        "actifs": sum(1 for compte in comptes if compte.is_active),
        "staff": sum(1 for compte in comptes if compte.is_staff),
        "mot_de_passe_a_changer": sum(
            1 for compte in comptes if compte.force_password_change
        ),
    }
    return render(request, "home/index.html", {"comptes": comptes, "stats": stats})


def accessibilite(request):
    """Déclaration d'accessibilité de l'interface métier."""
    return render(request, "home/accessibilite.html")


def robots(request):
    """robots.txt : outil interne, indexation interdite partout."""
    return HttpResponse("User-agent: *\nDisallow: /\n", content_type="text/plain")


@staff_member_required
def administration(request):
    """Tableau de bord d'administration (staff)."""
    return render(request, "home/administration.html")
