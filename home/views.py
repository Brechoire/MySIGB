from django.contrib.admin.views.decorators import staff_member_required
from django.http import HttpResponse
from django.shortcuts import render

from accounts.models import Compte


def index(request):
    """Page d'accueil : présentation + annuaire des structures (staff uniquement).

    L'annuaire (usernames, noms, rôles, dernière connexion, forçage) n'est
    visible que par le staff : il expose la structure interne et la posture
    de sécurité des comptes. Les autres connectés voient la présentation et
    le compteur total uniquement.
    """
    if request.user.is_staff:
        comptes = list(Compte.objects.order_by("username"))
    else:
        comptes = []
    stats = {
        "total": Compte.objects.count(),
        "actifs": sum(1 for compte in Compte.objects.filter(is_active=True)),
        # Comptes des structures : le superuser (administrateur technique)
        # est exclu du décompte.
        "staff": Compte.objects.filter(is_staff=True, is_superuser=False).count(),
        "mot_de_passe_a_changer": Compte.objects.filter(force_password_change=True).count(),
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
