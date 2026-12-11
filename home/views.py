from django.contrib.admin.views.decorators import staff_member_required
from django.http import HttpResponse
from django.shortcuts import render

from accounts.models import Compte

# Champs utilisés par l'annuaire de la page d'accueil. Toute nouvelle colonne
# affichée doit être ajoutée ici pour éviter un chargement différé par ligne.
CHAMPS_ANNUAIRE = (
    "username",
    "first_name",
    "last_name",
    "is_superuser",
    "is_staff",
    "is_active",
    "force_password_change",
    "last_login",
)


def index(request):
    """Page d'accueil : présentation + annuaire des structures (staff uniquement).

    L'annuaire (usernames, noms, rôles, dernière connexion, forçage) n'est
    visible que par le staff : il expose la structure interne et la posture
    de sécurité des comptes. Les autres connectés voient la présentation et
    le compteur total uniquement.
    """
    if request.user.is_staff:
        comptes = list(
            Compte.objects.order_by("username").only(*CHAMPS_ANNUAIRE)
        )
        # L'annuaire est déjà chargé : inutile de refaire des COUNT en base.
        # Comptes des structures : le superuser (administrateur technique)
        # est exclu du décompte.
        stats = {
            "total": len(comptes),
            "actifs": sum(1 for compte in comptes if compte.is_active),
            "staff": sum(
                1 for compte in comptes
                if compte.is_staff and not compte.is_superuser
            ),
            "mot_de_passe_a_changer": sum(
                1 for compte in comptes if compte.force_password_change
            ),
        }
    else:
        comptes = []
        # Seul le total est affiché aux non-staff.
        stats = {"total": Compte.objects.count()}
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
