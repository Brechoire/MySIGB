"""Vues de personnalisation de l'identité du réseau."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render

from identite.forms import IdentiteReseauForm
from identite.models import IdentiteReseau


@login_required
def personnalisation(request):
    """Édition de l'identité du réseau, réservée aux superusers."""
    if not request.user.is_superuser:
        raise PermissionDenied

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

    return render(
        request,
        "identite/personnalisation.html",
        {"form": form, "identite": identite},
    )
