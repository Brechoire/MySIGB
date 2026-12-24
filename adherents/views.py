"""Vues des adhérents : liste, recherche, suggestions, fiche et modification.

Les coordonnées personnelles ne figurent jamais dans la liste ni dans les
suggestions ; elles ne sont rendues que sur la fiche et le formulaire de
modification, protégés par les permissions de page.
"""
from urllib.parse import urlencode

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from acces.regles import utilisateur_peut_voir_vue
from catalogue.models import Site
from prets.models import ParametresRetards
from prets.services import historique_adherent, prets_en_cours_adherent

from .forms import ModifierAdherentForm
from .models import Adherent
from .opac import MotDePasseForm
from .services import (
    MAX_SUGGESTIONS,
    PAR_PAGE,
    filtrer_adherents,
    lire_recherche,
    localisation_par_defaut,
    recherche_demandee,
    url_retour_sure,
)


def _libelle_retour(retour_url: str) -> str:
    """Libellé du lien de retour adapté à la page d'origine."""
    chemin = retour_url.split("?", 1)[0].split("#", 1)[0]
    if chemin.startswith("/catalogue/exemplaires"):
        return "Retour aux exemplaires"
    if chemin.startswith("/catalogue/"):
        dernier = chemin.rstrip("/").rsplit("/", 1)[-1]
        if dernier.isdigit():
            return "Retour à la notice"
        return "Retour au catalogue"
    return "Retour à la liste des adhérents"


def _url_fiche(adherent: Adherent, retour_url: str) -> str:
    url = reverse("adherents:detail", args=[adherent.legacy_empr_id])
    if retour_url:
        return f"{url}?{urlencode({'next': retour_url})}"
    return url


def _libelle_statut(adherent: Adherent) -> str:
    if adherent.statut is None:
        return ""
    return adherent.statut.libelle or "Statut sans libellé"


def _suggestion_adherent(adherent: Adherent) -> dict[str, str]:
    """Champs publics déjà affichés dans la liste, sans coordonnées."""
    return {
        "url": reverse("adherents:detail", args=[adherent.legacy_empr_id]),
        "nom_complet": adherent.nom_complet,
        "nom": adherent.nom,
        "prenom": adherent.prenom,
        "code_barres": adherent.code_barres or "",
        "site": adherent.site.libelle if adherent.site else "",
        "statut": _libelle_statut(adherent),
        "date_expiration": (
            adherent.date_expiration.strftime("%d/%m/%Y")
            if adherent.date_expiration
            else ""
        ),
    }


@never_cache
def mediatheques(request):
    sites = Site.objects.annotate(effectif=Count("adherents"))
    return render(request, "adherents/mediatheques.html", {"sites": sites})


@never_cache
def index(request):
    """Liste paginée des adhérents, chargée uniquement sur critères."""
    if recherche_demandee(request):
        recherche = lire_recherche(
            request, compte=request.user, avec_referentiels=True
        )
        sites = recherche.sites
    else:
        recherche = lire_recherche(request, compte=request.user)
        sites = list(Site.objects.only("pk", "libelle"))
    recherche_effectuee = recherche.a_des_criteres
    peut_voir_prets = utilisateur_peut_voir_vue(request.user, "prets:index")
    page = None
    if recherche_effectuee:
        adherents = filtrer_adherents(
            recherche, avec_prets=peut_voir_prets
        )
        page = Paginator(adherents, PAR_PAGE).get_page(request.GET.get("page"))
    site_defaut_id = localisation_par_defaut(request.user)
    site_defaut = next(
        (site for site in sites if site.pk == site_defaut_id), None
    )

    return render(
        request,
        "adherents/index.html",
        {
            "page": page,
            "q": recherche.q,
            "categories": recherche.categories,
            "sites": sites,
            "site_defaut": site_defaut,
            "statuts": recherche.statuts,
            "filtres": recherche.filtres,
            "tri": recherche.tri,
            "nb_filtres_actifs": recherche.nb_filtres_actifs,
            "recherche_effectuee": recherche_effectuee,
            "peut_voir_prets": peut_voir_prets,
        },
    )


@require_GET
@never_cache
def suggestions(request):
    """Retourne jusqu'à huit suggestions d'adhérents pour l'autocomplétion."""
    if len(request.GET.get("q", "").strip()) < 2:
        return JsonResponse({"suggestions": []})
    recherche = lire_recherche(request, compte=request.user)
    adherents = filtrer_adherents(recherche, suggestions=True)[:MAX_SUGGESTIONS]
    resultats = [_suggestion_adherent(adherent) for adherent in adherents]
    return JsonResponse({"suggestions": resultats})


@never_cache
def detail(request, empr_id: int):
    """Fiche d'un adhérent (identité, adhésion, groupes et coordonnées)."""
    adherent = get_object_or_404(
        Adherent.objects.select_related(
            "categorie", "statut", "code_stat", "site"
        ).prefetch_related("groupes"),
        legacy_empr_id=empr_id,
    )
    retour_url = url_retour_sure(request, reverse("adherents:index"))
    contexte = {
        "adherent": adherent,
        "retour_url": retour_url,
        "retour_libelle": _libelle_retour(retour_url),
    }
    if utilisateur_peut_voir_vue(request.user, "prets:index"):
        prets_en_cours = list(prets_en_cours_adherent(adherent))
        historique = historique_adherent(adherent)
        contexte.update(
            {
                "peut_voir_prets": True,
                "prets_en_cours": prets_en_cours,
                "nb_prets_en_cours": len(prets_en_cours),
                "nb_retards_en_cours": sum(
                    1 for pret in prets_en_cours if pret.est_en_retard
                ),
                "derniers_prets": list(historique[:5]),
                "nb_historique": historique.count(),
                "parametres_retards": ParametresRetards.charger(),
            }
        )
    else:
        contexte["peut_voir_prets"] = False
    return render(request, "adherents/detail.html", contexte)


@never_cache
def modifier(request, empr_id: int):
    """Formulaire de modification locale d'une fiche adhérent."""
    if not utilisateur_peut_voir_vue(request.user, "adherents:detail"):
        raise PermissionDenied
    adherent = get_object_or_404(Adherent, legacy_empr_id=empr_id)
    retour_url = url_retour_sure(request, reverse("adherents:index"))
    if request.method == "POST":
        form = ModifierAdherentForm(request.POST, instance=adherent)
        if form.is_valid():
            adherent = form.save()
            if form.has_changed():
                messages.success(request, "La fiche de l’adhérent a été mise à jour.")
            else:
                messages.info(request, "Aucune modification à enregistrer.")
            return redirect(_url_fiche(adherent, retour_url))
    else:
        form = ModifierAdherentForm(instance=adherent)
    return render(
        request,
        "adherents/modifier.html",
        {
            "adherent": adherent,
            "form": form,
            "form_opac": MotDePasseForm(),
            "retour_url": retour_url,
        },
    )
