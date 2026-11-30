from django.http import Http404
from django.shortcuts import render

from .services import get_plan, list_plans, rendre_markdown_avec_sommaire


def _sans_doublon_titre(titre: str, contenu: str) -> str:
    """Retire le premier H1 Markdown quand il répète le titre de l'en-tête.

    Le titre du plan est déjà affiché en ``h1`` par le gabarit ; sans cela,
    le même intitulé apparaîtrait deux fois de suite.
    """
    lignes = contenu.splitlines(keepends=True)
    for index, ligne in enumerate(lignes):
        depouillee = ligne.strip()
        if not depouillee:
            continue
        if depouillee == f"# {titre.strip()}":
            return "".join(lignes[:index] + lignes[index + 1 :])
        return contenu
    return contenu


def index(request):
    plans = list_plans()
    dernier = plans[-1] if plans else None
    return render(
        request,
        "changelog/index.html",
        {
            "plans": plans,
            "plans_recents": list(reversed(plans)),
            "dernier": dernier,
            "total": len(plans),
        },
    )


def detail(request, numero: str):
    plan = get_plan(numero)
    if plan is None:
        raise Http404("Plan introuvable")
    plan["contenu_html"], sommaire = rendre_markdown_avec_sommaire(
        _sans_doublon_titre(plan.get("titre", ""), plan.get("contenu", ""))
    )
    plans = list_plans()
    noms = [entree["nom"] for entree in plans]
    try:
        position = noms.index(plan["nom"])
    except ValueError:
        position = None
    precedent = plans[position - 1] if position else None
    suivant = (
        plans[position + 1]
        if position is not None and position + 1 < len(plans)
        else None
    )
    return render(
        request,
        "changelog/detail.html",
        {"plan": plan, "sommaire": sommaire, "precedent": precedent, "suivant": suivant},
    )
