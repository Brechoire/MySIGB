"""Vues de personnalisation de l'identité du réseau."""
from django.contrib import messages
from django.shortcuts import redirect, render

from acces.decorateurs import superuser_requis
from identite.forms import IdentiteReseauForm
from identite.models import IdentiteReseau


@superuser_requis
def personnalisation(request):
    """Édition de l'identité du réseau, réservée aux superusers."""
    identite = IdentiteReseau.charger()
    form = IdentiteReseauForm(
        request.POST or None,
        request.FILES or None,
        instance=identite,
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Identité du réseau mise à jour.")
        return redirect("identite:personnalisation")

    # Ne pas exposer l'instance liée au formulaire : après une erreur, elle
    # porte le fichier uploadé non enregistré. Le context processor fournit
    # l'identité persistée pour le header et l'aperçu.
    return render(
        request,
        "identite/personnalisation.html",
        {"form": form},
    )
