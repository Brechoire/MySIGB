"""Vues des prêts : encours, retards et historique par adhérent (lecture seule)."""
from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from acces.decorateurs import superuser_requis
from acces.regles import utilisateur_peut_voir_vue
from adherents.models import Adherent

from .forms import ParametresRetardsForm
from .models import ParametresRetards
from .services import (
    PAR_PAGE,
    STATUTS,
    chiffres_retards,
    compteurs_prets,
    filtrer_prets,
    historique_adherent,
    liens_tri,
    lire_recherche,
    prets_en_cours_adherent,
    recherche_demandee,
    site_impose_pour,
    statistiques_retards,
)


def _liste_prets(request, *, retard_impose: bool):
    site_impose_id = (
        site_impose_pour(request.user) if retard_impose else None
    )
    recherche = lire_recherche(request, site_impose=site_impose_id)
    recherche_effectuee = recherche_demandee(request)
    page = None
    stats_retards = None
    if recherche_effectuee:
        prets = filtrer_prets(recherche, retard_impose=retard_impose)
        page = Paginator(prets, PAR_PAGE).get_page(request.GET.get("page"))
        stats_retards = chiffres_retards(prets) if retard_impose else None
    elif retard_impose:
        stats_retards = statistiques_retards(site_id=site_impose_id)
    site_impose = next(
        (
            site
            for site in recherche.sites
            if site.pk == site_impose_id
        ),
        None,
    )
    return render(
        request,
        "prets/liste.html",
        {
            "page": page,
            "q": recherche.q,
            "statut": "en_retard" if retard_impose else recherche.statut,
            "site_filtre": recherche.site,
            "sites": recherche.sites,
            "tri": recherche.tri,
            "sens": recherche.sens,
            "liens_tri": liens_tri(recherche),
            "statuts": STATUTS,
            "nb_filtres_actifs": recherche.nb_filtres_actifs(
                retard_impose=retard_impose
            ),
            "compteurs": compteurs_prets(),
            "stats_retards": stats_retards,
            "site_impose": site_impose,
            "mode_retard": retard_impose,
            "recherche_effectuee": recherche_effectuee,
            "parametres_retards": ParametresRetards.charger(),
        },
    )


@never_cache
def index(request):
    """Liste des prêts en cours (recherche, filtres, tri, pagination)."""
    return _liste_prets(request, retard_impose=False)


@never_cache
def retards(request):
    """Liste des prêts en cours dont la date de retour prévue est dépassée."""
    return _liste_prets(request, retard_impose=True)


def _adherent_et_retour(request, empr_id: int):
    """Adhérent, droit sur sa fiche et URL de retour des pages Prêts."""
    adherent = get_object_or_404(
        Adherent.objects.select_related("categorie", "statut", "site"),
        legacy_empr_id=empr_id,
    )
    peut_voir_fiche = utilisateur_peut_voir_vue(
        request.user, "adherents:detail"
    )
    retour_url = (
        reverse("adherents:detail", args=[adherent.legacy_empr_id])
        if peut_voir_fiche
        else reverse("prets:index")
    )
    return adherent, peut_voir_fiche, retour_url


@never_cache
def adherent_detail(request, empr_id: int):
    """Prêts en cours et historique paginé d'un adhérent (sans coordonnées)."""
    adherent, peut_voir_fiche, retour_url = _adherent_et_retour(request, empr_id)
    prets_en_cours = list(prets_en_cours_adherent(adherent))
    nb_retards = sum(1 for pret in prets_en_cours if pret.est_en_retard)
    page = Paginator(historique_adherent(adherent), PAR_PAGE).get_page(
        request.GET.get("page")
    )
    return render(
        request,
        "prets/adherent.html",
        {
            "adherent": adherent,
            "prets_en_cours": prets_en_cours,
            "nb_prets_en_cours": len(prets_en_cours),
            "nb_retards_en_cours": nb_retards,
            "page": page,
            "nb_historique": page.paginator.count,
            "peut_voir_fiche": peut_voir_fiche,
            "retour_url": retour_url,
            "parametres_retards": ParametresRetards.charger(),
        },
    )


@never_cache
def historique(request, empr_id: int):
    """Historique des prêts archivés d'un adhérent, paginé."""
    adherent, peut_voir_fiche, retour_url = _adherent_et_retour(request, empr_id)
    page = Paginator(historique_adherent(adherent), PAR_PAGE).get_page(
        request.GET.get("page")
    )
    return render(
        request,
        "prets/historique.html",
        {
            "adherent": adherent,
            "page": page,
            "nb_historique": page.paginator.count,
            "peut_voir_fiche": peut_voir_fiche,
            "retour_url": retour_url,
        },
    )


@superuser_requis
@require_http_methods(["GET", "POST"])
def parametres_retards(request):
    """Configurer les seuils et couleurs d'affichage des retards."""
    parametres = ParametresRetards.charger()
    if request.method == "POST":
        form = ParametresRetardsForm(request.POST, instance=parametres)
        if form.is_valid():
            form.save()
            messages.success(request, "Paramètres des retards enregistrés.")
            return redirect("prets_admin:parametres")
        parametres.refresh_from_db()
    else:
        form = ParametresRetardsForm(instance=parametres)
    return render(
        request,
        "prets/administration_parametres.html",
        {"form": form, "parametres_retards": parametres},
    )
