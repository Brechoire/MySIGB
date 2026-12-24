"""Vues des paniers d'exemplaires : accès par rôle et partages."""
from __future__ import annotations

from urllib.parse import urlencode

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.functional import cached_property
from django.views.decorators.cache import never_cache
from django.views.decorators.http import (
    require_GET,
    require_http_methods,
    require_POST,
)

from acces.decorateurs import superuser_requis
from catalogue.models import Exemplaire

from .forms import (
    AjouterExemplaireForm,
    DeplacerSelectionForm,
    ModifierPartageForm,
    PanierForm,
    PartagePanierForm,
    PointerExemplaireForm,
    ScanCodeBarresForm,
    ValidationPanierPMBForm,
)
from .models import (
    LigneExemplaire,
    Panier,
    PanierPMBEnAttente,
    PartagePanier,
    RolePanier,
    TypePanier,
)
from .services import (
    LIGNES_PAR_PAGE,
    PAR_PAGE,
    compteurs_panier,
    lignes_panier,
    liste_paniers,
    modifier_role_partage,
    paniers_accessibles,
    partages_tries_panier,
    role_effectif,
    role_suffisant,
    url_retour_sure,
)
from .services import (
    ajouter_exemplaire as ajouter_exemplaire_au_panier,
)
from .services import ajouter_par_scan as ajouter_par_scan_service
from .services import deplacer_lignes as deplacer_lignes_service
from .services import depointer_lignes as depointer_lignes_service
from .services import pointer_ligne as pointer_ligne_service
from .services import pointer_lignes as pointer_lignes_service
from .services import pointer_non_pointes as pointer_non_pointes_service
from .services import pointer_par_scan as pointer_par_scan_service
from .services import reinitialiser_pointages as reinitialiser_pointages_service
from .services import retirer_lignes as retirer_lignes_service
from .services import supprimer_partage as retirer_partage
from .services import vider_panier as vider_panier_service

RELATIONS_EXEMPLAIRE = (
    "notice",
    "bulletin__notice",
    "site",
    "section",
    "type_document",
    "statut",
)


class _PaginatorTotal(Paginator):
    """Paginator dont le total a déjà été compté par une agrégation."""

    def __init__(self, object_list, per_page: int, total: int, **kwargs):
        self._total = total
        super().__init__(object_list, per_page, **kwargs)

    @cached_property
    def count(self) -> int:
        return self._total


def _panier_pour(
    request,
    panier_id: int,
    role_minimum: str = RolePanier.LECTEUR,
) -> Panier:
    """Panier accessible au compte avec au moins le rôle demandé.

    404 si le panier n'est pas accessible (sans révéler son existence), 403
    si le rôle effectif est insuffisant.
    """
    panier = get_object_or_404(
        paniers_accessibles(request.user),
        pk=panier_id,
    )
    if not role_suffisant(panier.role_effectif, role_minimum):
        raise PermissionDenied
    return panier


def _partage_du_panier(panier: Panier, partage_id: int) -> PartagePanier:
    return get_object_or_404(
        PartagePanier.objects.select_related("compte", "groupe", "site"),
        pk=partage_id,
        panier=panier,
    )


def _entier_positif(valeur) -> int | None:
    if not isinstance(valeur, str) or not valeur.isascii() or not valeur.isdigit():
        return None
    identifiant = int(valeur)
    return identifiant if identifiant > 0 else None


def _entiers_positifs(valeurs) -> set[int]:
    resultat: set[int] = set()
    for valeur in valeurs:
        identifiant = _entier_positif(str(valeur).strip())
        if identifiant is not None:
            resultat.add(identifiant)
    return resultat


def _cle_selection(panier: Panier) -> str:
    return f"panier_selection_{panier.pk}"


def _ids_selection_session(request, panier: Panier) -> set[int]:
    return _entiers_positifs(request.session.get(_cle_selection(panier), []))


def _ecrire_selection(request, panier: Panier, ids) -> None:
    ids_valides = sorted({i for i in ids if isinstance(i, int) and i > 0})
    if ids_valides:
        request.session[_cle_selection(panier)] = ids_valides
    else:
        request.session.pop(_cle_selection(panier), None)
    request.session.modified = True


def _ids_selection_valides(request, panier: Panier) -> set[int]:
    ids = _ids_selection_session(request, panier)
    if not ids:
        return set()
    valides = set(
        LigneExemplaire.objects.filter(
            panier=panier,
            pk__in=ids,
        ).values_list("pk", flat=True)
    )
    if valides != ids:
        _ecrire_selection(request, panier, valides)
    return valides


def _cible_lignes(request, panier: Panier) -> set[int]:
    """Ligne unique désignée par ``ligne_id`` ou sélection mémorisée."""
    valeur = request.POST.get("ligne_id")
    if valeur is not None:
        identifiant = _entier_positif(valeur.strip())
        if identifiant is None:
            raise Http404("Ligne introuvable.")
        ligne = get_object_or_404(
            LigneExemplaire, pk=identifiant, panier=panier
        )
        return {ligne.pk}
    return _ids_selection_valides(request, panier)


def _detail_url(panier: Panier) -> str:
    return reverse("paniers:detail", args=[panier.pk])


def _detail_scan_url(panier: Panier) -> str:
    return f"{_detail_url(panier)}?scan=1#inventaire"


def _retour_detail(request, panier: Panier) -> str:
    return url_retour_sure(request, _detail_url(panier))


@never_cache
@require_GET
def index(request):
    """Liste paginée des paniers accessibles au compte connecté."""
    paniers = liste_paniers(request.user)
    page = Paginator(paniers, PAR_PAGE).get_page(request.GET.get("page"))
    return render(
        request,
        "paniers/index.html",
        {
            "page": page,
            "nb_paniers": page.paginator.count,
        },
    )


@never_cache
@require_http_methods(["GET", "POST"])
def creer(request):
    """Création d'un panier d'exemplaires privé par défaut."""
    next_url = url_retour_sure(request)
    retour_url = next_url or reverse("paniers:index")
    if request.method == "POST":
        form = PanierForm(request.POST)
        if form.is_valid():
            panier = form.save(commit=False)
            panier.proprietaire = request.user
            panier.type = TypePanier.EXEMPLAIRES
            panier.save()
            messages.success(request, f"Le panier « {panier.nom} » a été créé.")
            cible = url_retour_sure(
                request,
                reverse("paniers:detail", args=[panier.pk]),
            )
            return redirect(cible)
    else:
        form = PanierForm()
    return render(
        request,
        "paniers/form.html",
        {
            "form": form,
            "panier": None,
            "titre": "Nouveau panier",
            "intro": (
                "Créez un panier pour regrouper des exemplaires du catalogue. "
                "Il reste privé jusqu'à ce que vous le partagiez avec un "
                "compte, un groupe ou un site."
            ),
            "submit_label": "Créer le panier",
            "retour_url": retour_url,
            "retour_libelle": "Retour aux paniers",
            "next_url": next_url,
        },
    )


@never_cache
@require_GET
def detail(request, panier_id: int):
    """Détail d'un panier accessible : compteurs, filtres et lignes paginées."""
    panier = _panier_pour(request, panier_id)
    compteurs = compteurs_panier(panier)
    total = compteurs["total"]
    pointes = compteurs["pointes"]
    recherche = (request.GET.get("q") or "").strip()[:100]
    etat = request.GET.get("etat", "")
    if etat not in ("pointes", "non_pointes"):
        etat = ""
    lignes = lignes_panier(panier, recherche=recherche, etat=etat)
    if recherche or etat:
        page = Paginator(lignes, LIGNES_PAR_PAGE).get_page(
            request.GET.get("page")
        )
    else:
        page = _PaginatorTotal(
            lignes,
            LIGNES_PAR_PAGE,
            total=total,
        ).get_page(request.GET.get("page"))
    role = panier.role_effectif
    peut_contribuer = role_suffisant(role, RolePanier.CONTRIBUTEUR)
    peut_gerer = role_suffisant(role, RolePanier.GESTIONNAIRE)
    selection_ids = (
        _ids_selection_valides(request, panier)
        if peut_contribuer
        else set()
    )
    nb_selection = len(selection_ids)
    form_deplacer = (
        DeplacerSelectionForm(compte=request.user, panier=panier)
        if peut_gerer and nb_selection
        else None
    )
    focus_scan = request.GET.get("scan") == "1" and peut_contribuer
    return render(
        request,
        "paniers/detail.html",
        {
            "panier": panier,
            "page": page,
            "nb_lignes": total,
            "nb_pointes": pointes,
            "nb_non_pointes": total - pointes,
            "role_effectif": role,
            "role_libelle": panier.role_effectif_libelle,
            "est_proprietaire": panier.proprietaire_id == request.user.pk,
            "peut_modifier": peut_gerer,
            "peut_gerer_partages": role_suffisant(
                role, RolePanier.PROPRIETAIRE
            ),
            "peut_supprimer": role_suffisant(role, RolePanier.PROPRIETAIRE),
            "peut_ajouter": peut_contribuer,
            "peut_contribuer": peut_contribuer,
            "peut_gerer": peut_gerer,
            "recherche": recherche,
            "etat": etat,
            "filtre_actif": bool(recherche or etat),
            "nb_resultats": page.paginator.count,
            "selection_ids": selection_ids,
            "nb_selection": nb_selection,
            "page_ids": ",".join(str(ligne.pk) for ligne in page.object_list),
            "form_scan_pointer": ScanCodeBarresForm(
                auto_id="id_pointer_%s",
                autofocus=focus_scan,
            ),
            "form_scan_ajouter": ScanCodeBarresForm(
                auto_id="id_ajouter_%s",
            ),
            "form_deplacer": form_deplacer,
            "focus_scan": focus_scan,
        },
    )


@never_cache
@require_http_methods(["GET", "POST"])
def modifier(request, panier_id: int):
    """Modification du nom et du commentaire, dès le rôle Gestionnaire."""
    panier = _panier_pour(request, panier_id, RolePanier.GESTIONNAIRE)
    next_url = url_retour_sure(request)
    retour_url = next_url or reverse("paniers:detail", args=[panier.pk])
    if request.method == "POST":
        form = PanierForm(request.POST, instance=panier)
        if form.is_valid():
            modifie = form.has_changed()
            panier = form.save()
            if modifie:
                messages.success(request, "Le panier a été mis à jour.")
            else:
                messages.info(request, "Aucune modification à enregistrer.")
            return redirect(
                url_retour_sure(
                    request,
                    reverse("paniers:detail", args=[panier.pk]),
                )
            )
    else:
        form = PanierForm(instance=panier)
    return render(
        request,
        "paniers/form.html",
        {
            "form": form,
            "panier": panier,
            "titre": "Modifier le panier",
            "intro": "Modifiez le nom ou le commentaire de ce panier.",
            "submit_label": "Enregistrer les modifications",
            "retour_url": retour_url,
            "retour_libelle": f"Retour au panier « {panier.nom} »",
            "next_url": next_url,
        },
    )


@never_cache
@require_http_methods(["GET", "POST"])
def supprimer(request, panier_id: int):
    """Confirmation et suppression d'un panier, sans toucher aux fiches."""
    panier = _panier_pour(request, panier_id, RolePanier.PROPRIETAIRE)
    if request.method == "POST":
        nom = panier.nom
        panier.delete()
        messages.success(
            request,
            (
                f"Le panier « {nom} » a été supprimé. "
                "Les fiches des exemplaires sont conservées."
            ),
        )
        return redirect("paniers:index")
    return render(
        request,
        "paniers/confirmer_suppression.html",
        {
            "panier": panier,
            "nb_lignes": panier.lignes_exemplaires.count(),
        },
    )


@never_cache
@require_http_methods(["GET", "POST"])
def ajouter_exemplaire(request):
    """Choix d'un panier accessible puis ajout idempotent d'un exemplaire."""
    identifiant = _entier_positif(
        request.POST.get("exemplaire") or request.GET.get("exemplaire")
    )
    if identifiant is None:
        raise Http404("Exemplaire introuvable.")
    exemplaire = get_object_or_404(
        Exemplaire.objects.select_related(*RELATIONS_EXEMPLAIRE),
        pk=identifiant,
    )

    next_url = url_retour_sure(request)
    retour_url = next_url or reverse("paniers:index")

    if request.method == "POST":
        form = AjouterExemplaireForm(
            request.POST,
            compte=request.user,
        )
        if form.is_valid():
            panier = form.cleaned_data["panier"]
            if not role_suffisant(panier.role_effectif, RolePanier.CONTRIBUTEUR):
                raise PermissionDenied
            _ligne, creee = ajouter_exemplaire_au_panier(
                panier,
                exemplaire,
                request.user,
            )
            if creee:
                messages.success(
                    request,
                    f"Exemplaire ajouté au panier « {panier.nom} ».",
                )
            else:
                messages.info(
                    request,
                    (
                        "Cet exemplaire est déjà présent dans le panier "
                        f"« {panier.nom} »."
                    ),
                )
            return redirect("paniers:detail", panier_id=panier.pk)
    else:
        form = AjouterExemplaireForm(
            compte=request.user,
        )

    paniers_disponibles = form.fields["panier"].queryset
    lien_ajout = reverse("paniers:ajouter_exemplaire")
    url_ajout = f"{lien_ajout}?{urlencode({'exemplaire': exemplaire.pk, 'next': retour_url})}"
    lien_creation = (
        f"{reverse('paniers:creer')}?{urlencode({'next': url_ajout})}"
    )

    return render(
        request,
        "paniers/ajouter.html",
        {
            "exemplaire": exemplaire,
            "form": form,
            "paniers_disponibles": paniers_disponibles,
            "retour_url": retour_url,
            "next_url": next_url,
            "lien_creation": lien_creation,
        },
    )


@never_cache
@require_POST
def pointer_scan(request, panier_id: int):
    """Pointer par scan une ligne déjà présente dans le panier."""
    panier = _panier_pour(request, panier_id, RolePanier.CONTRIBUTEUR)
    form = ScanCodeBarresForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Saisissez un code-barres à pointer.")
        return redirect(_detail_scan_url(panier))
    code = form.cleaned_data["code_barres"]
    statut, _ligne = pointer_par_scan_service(panier, code, request.user)
    if statut == "pointe":
        messages.success(request, f"L'exemplaire « {code} » a été pointé.")
    elif statut == "deja_pointe":
        messages.info(request, f"L'exemplaire « {code} » est déjà pointé.")
    elif statut == "ambigu":
        messages.error(
            request,
            (
                f"Plusieurs exemplaires du panier portent le code-barres "
                f"« {code} » ; aucun pointage effectué."
            ),
        )
    else:
        messages.error(
            request,
            (
                f"Aucun exemplaire du panier ne porte le code-barres "
                f"« {code} » ; aucun changement."
            ),
        )
    return redirect(_detail_scan_url(panier))


@never_cache
@require_POST
def ajouter_scan(request, panier_id: int):
    """Ajouter par scan un exemplaire du catalogue au panier (non pointé)."""
    panier = _panier_pour(request, panier_id, RolePanier.CONTRIBUTEUR)
    form = ScanCodeBarresForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Saisissez un code-barres à ajouter.")
        return redirect(_detail_scan_url(panier))
    code = form.cleaned_data["code_barres"]
    statut, _ligne = ajouter_par_scan_service(panier, code, request.user)
    if statut == "ajoute":
        messages.success(
            request,
            (
                f"L'exemplaire « {code} » a été ajouté au panier "
                "(non pointé)."
            ),
        )
    elif statut == "deja_present":
        messages.info(
            request,
            f"L'exemplaire « {code} » est déjà présent dans le panier.",
        )
    elif statut == "ambigu":
        messages.error(
            request,
            (
                f"Plusieurs exemplaires du catalogue portent le code-barres "
                f"« {code} » ; aucun ajout effectué."
            ),
        )
    else:
        messages.error(
            request,
            (
                f"Aucun exemplaire du catalogue ne porte le code-barres "
                f"« {code} » ; aucun ajout effectué."
            ),
        )
    return redirect(_detail_scan_url(panier))


@never_cache
@require_POST
def pointer_lignes(request, panier_id: int):
    """Pointer une ligne désignée ou la sélection mémorisée."""
    panier = _panier_pour(request, panier_id, RolePanier.CONTRIBUTEUR)
    cibles = _cible_lignes(request, panier)
    if not cibles:
        messages.info(request, "Aucune ligne sélectionnée.")
    else:
        nb = pointer_lignes_service(panier, cibles, request.user)
        if nb:
            messages.success(
                request, f"{nb} exemplaire(s) pointé(s)."
            )
        else:
            messages.info(request, "Aucun exemplaire n'était à pointer.")
    return redirect(_retour_detail(request, panier))


@never_cache
@require_POST
def depointer_lignes(request, panier_id: int):
    """Dépointer une ligne désignée ou la sélection mémorisée."""
    panier = _panier_pour(request, panier_id, RolePanier.CONTRIBUTEUR)
    cibles = _cible_lignes(request, panier)
    if not cibles:
        messages.info(request, "Aucune ligne sélectionnée.")
    else:
        nb = depointer_lignes_service(panier, cibles)
        if nb:
            messages.success(
                request, f"{nb} exemplaire(s) dépointé(s)."
            )
        else:
            messages.info(request, "Aucun exemplaire n'était pointé.")
    return redirect(_retour_detail(request, panier))


@never_cache
@require_POST
def retirer_lignes(request, panier_id: int):
    """Retirer une ligne désignée ou la sélection mémorisée du panier."""
    panier = _panier_pour(request, panier_id, RolePanier.CONTRIBUTEUR)
    cibles = _cible_lignes(request, panier)
    if not cibles:
        messages.info(request, "Aucune ligne sélectionnée.")
    else:
        nb = retirer_lignes_service(panier, cibles)
        if nb:
            restantes = _ids_selection_session(request, panier) - cibles
            _ecrire_selection(request, panier, restantes)
            messages.success(
                request, f"{nb} ligne(s) retirée(s) du panier."
            )
        else:
            messages.info(request, "Aucune ligne à retirer.")
    return redirect(_retour_detail(request, panier))


@never_cache
@require_POST
def deplacer_lignes(request, panier_id: int):
    """Déplacer la sélection vers un panier compatible accessible."""
    panier = _panier_pour(request, panier_id, RolePanier.GESTIONNAIRE)
    cibles = _ids_selection_valides(request, panier)
    if not cibles:
        messages.info(request, "Aucune ligne sélectionnée.")
        return redirect(_retour_detail(request, panier))
    form = DeplacerSelectionForm(
        request.POST,
        compte=request.user,
        panier=panier,
    )
    if not form.is_valid():
        messages.error(
            request,
            "Choisissez un panier de destination compatible et accessible.",
        )
        return redirect(_retour_detail(request, panier))
    destination = form.cleaned_data["destination"]
    deplaces, conflits = deplacer_lignes_service(
        panier, destination, cibles
    )
    _ecrire_selection(request, panier, set())
    if deplaces:
        messages.success(
            request,
            (
                f"{deplaces} exemplaire(s) déplacé(s) vers "
                f"« {destination.nom} »."
            ),
        )
    else:
        messages.info(request, "Aucun exemplaire n'a été déplacé.")
    if conflits:
        messages.warning(
            request,
            (
                f"{conflits} exemplaire(s) déjà présent(s) dans le panier de "
                "destination ont été conservé(s) dans ce panier."
            ),
        )
    return redirect(_retour_detail(request, panier))


@never_cache
@require_POST
def pointer_non_pointes(request, panier_id: int):
    """Pointer tous les exemplaires non pointés du panier."""
    panier = _panier_pour(request, panier_id, RolePanier.CONTRIBUTEUR)
    nb = pointer_non_pointes_service(panier, request.user)
    if nb:
        messages.success(request, f"{nb} exemplaire(s) pointé(s).")
    else:
        messages.info(request, "Aucun exemplaire n'était à pointer.")
    return redirect(_retour_detail(request, panier))


@never_cache
@require_POST
def selection_enregistrer(request, panier_id: int):
    """Mémoriser la sélection courante en préservant les autres pages."""
    panier = _panier_pour(request, panier_id, RolePanier.CONTRIBUTEUR)
    page_ids = _entiers_positifs(
        (request.POST.get("page_ids") or "").split(",")
    )
    cochees = _entiers_positifs(request.POST.getlist("lignes"))
    ids_demandes = page_ids | cochees
    ids_existants = set(
        LigneExemplaire.objects.filter(
            panier=panier,
            pk__in=ids_demandes,
        ).values_list("pk", flat=True)
    )
    actuelles = _ids_selection_session(request, panier)
    nouvelles = (
        actuelles - (page_ids & ids_existants)
    ) | (cochees & ids_existants)
    if nouvelles:
        nouvelles = set(
            LigneExemplaire.objects.filter(
                panier=panier,
                pk__in=nouvelles,
            ).values_list("pk", flat=True)
        )
    _ecrire_selection(request, panier, nouvelles)
    messages.success(
        request,
        f"Sélection enregistrée ({len(nouvelles)} ligne(s)).",
    )
    return redirect(_retour_detail(request, panier))


@never_cache
@require_POST
def selection_effacer(request, panier_id: int):
    """Effacer la sélection mémorisée du panier."""
    panier = _panier_pour(request, panier_id, RolePanier.CONTRIBUTEUR)
    _ecrire_selection(request, panier, set())
    messages.info(request, "Sélection effacée.")
    return redirect(_retour_detail(request, panier))


@never_cache
@require_POST
def reinitialiser_pointages(request, panier_id: int):
    """Dépointer toutes les lignes du panier (Gestionnaire)."""
    panier = _panier_pour(request, panier_id, RolePanier.GESTIONNAIRE)
    nb = reinitialiser_pointages_service(panier)
    if nb:
        messages.success(
            request, f"{nb} pointage(s) réinitialisé(s)."
        )
    else:
        messages.info(request, "Aucun pointage à réinitialiser.")
    return redirect(_retour_detail(request, panier))


@never_cache
@require_POST
def vider_panier(request, panier_id: int):
    """Vider le panier de ses lignes (Gestionnaire)."""
    panier = _panier_pour(request, panier_id, RolePanier.GESTIONNAIRE)
    nb = vider_panier_service(panier)
    _ecrire_selection(request, panier, set())
    if nb:
        messages.success(
            request, f"Le panier a été vidé ({nb} ligne(s) retirée(s))."
        )
    else:
        messages.info(request, "Le panier était déjà vide.")
    return redirect(_retour_detail(request, panier))


@never_cache
@require_http_methods(["GET", "POST"])
def pointer_exemplaire(request):
    """Pointer un exemplaire déjà présent dans un panier accessible."""
    identifiant = _entier_positif(
        (
            request.POST.get("exemplaire")
            or request.GET.get("exemplaire")
            or ""
        ).strip()
    )
    if identifiant is None:
        raise Http404("Exemplaire introuvable.")
    exemplaire = get_object_or_404(
        Exemplaire.objects.select_related(*RELATIONS_EXEMPLAIRE),
        pk=identifiant,
    )
    next_url = url_retour_sure(request)
    retour_url = next_url or reverse("paniers:index")
    if request.method == "POST":
        form = PointerExemplaireForm(
            request.POST,
            compte=request.user,
            exemplaire=exemplaire,
        )
        if form.is_valid():
            panier = form.cleaned_data["panier"]
            ligne = get_object_or_404(
                LigneExemplaire,
                panier=panier,
                exemplaire=exemplaire,
            )
            ligne.panier = panier
            pointe = pointer_ligne_service(ligne, request.user)
            if pointe:
                messages.success(
                    request,
                    f"Exemplaire pointé dans le panier « {panier.nom} ».",
                )
            else:
                messages.info(
                    request,
                    (
                        "Cet exemplaire est déjà pointé dans le panier "
                        f"« {panier.nom} »."
                    ),
                )
            return redirect("paniers:detail", panier_id=panier.pk)
    else:
        form = PointerExemplaireForm(
            compte=request.user,
            exemplaire=exemplaire,
        )
    paniers_disponibles = form.fields["panier"].queryset
    url_ajout = f"{reverse('paniers:ajouter_exemplaire')}?{urlencode({'exemplaire': exemplaire.pk, 'next': retour_url})}"
    return render(
        request,
        "paniers/pointer.html",
        {
            "exemplaire": exemplaire,
            "form": form,
            "paniers_disponibles": paniers_disponibles,
            "retour_url": retour_url,
            "next_url": next_url,
            "url_ajout": url_ajout,
        },
    )


def _contexte_partages(
    panier: Panier,
    form: PartagePanierForm | None = None,
) -> dict:
    partages = partages_tries_panier(panier)
    entrees = [
        {
            "partage": partage,
            "form_role": ModifierPartageForm(
                instance=partage,
                auto_id=f"id_partage_{partage.pk}_%s",
            ),
        }
        for partage in partages
    ]
    return {
        "panier": panier,
        "partages": entrees,
        "form": form or PartagePanierForm(panier=panier),
    }


@never_cache
@require_GET
def partages(request, panier_id: int):
    """Gestion des partages d'un panier, réservée au rôle Propriétaire."""
    panier = _panier_pour(request, panier_id, RolePanier.PROPRIETAIRE)
    return render(
        request,
        "paniers/partages.html",
        _contexte_partages(panier),
    )


@never_cache
@require_POST
def ajouter_partage(request, panier_id: int):
    """Ajout POST d'un partage vers un seul destinataire."""
    panier = _panier_pour(request, panier_id, RolePanier.PROPRIETAIRE)
    form = PartagePanierForm(request.POST, panier=panier)
    if form.is_valid():
        try:
            partage = form.enregistrer()
        except ValidationError as exc:
            form.add_error(None, exc.messages)
        else:
            messages.success(
                request,
                (
                    f"Le panier est partagé avec {partage.type_cible_libelle.lower()} "
                    f"{partage.libelle_cible} "
                    f"({partage.get_role_display().lower()})."
                ),
            )
            return redirect("paniers:partages", panier_id=panier.pk)
    return render(
        request,
        "paniers/partages.html",
        _contexte_partages(panier, form),
    )


@never_cache
@require_POST
def modifier_partage(request, panier_id: int, partage_id: int):
    """Modification POST du rôle d'un partage existant."""
    panier = _panier_pour(request, panier_id, RolePanier.PROPRIETAIRE)
    partage = _partage_du_panier(panier, partage_id)
    form = ModifierPartageForm(request.POST, instance=partage)
    if form.is_valid():
        partage = modifier_role_partage(
            partage, form.cleaned_data["role"]
        )
        messages.success(
            request,
            (
                f"Le rôle de {partage.libelle_cible} est maintenant "
                f"« {partage.get_role_display()} »."
            ),
        )
    else:
        messages.error(request, "Le rôle choisi est invalide.")
    return redirect("paniers:partages", panier_id=panier.pk)


@never_cache
@require_POST
def supprimer_partage(request, panier_id: int, partage_id: int):
    """Retrait POST d'un partage, sans supprimer le panier."""
    panier = _panier_pour(request, panier_id, RolePanier.PROPRIETAIRE)
    partage = _partage_du_panier(panier, partage_id)
    libelle = partage.libelle_cible
    retirer_partage(partage)
    messages.success(
        request,
        f"Le partage avec {libelle} a été retiré.",
    )
    if role_effectif(panier, request.user) is None:
        return redirect("paniers:index")
    return redirect("paniers:partages", panier_id=panier.pk)


@superuser_requis
@never_cache
@require_GET
def paniers_pmb_en_attente(request):
    """Liste des paniers PMB importés en attente de validation."""
    attentes = list(
        PanierPMBEnAttente.objects.select_related("proprietaire_propose").order_by(
            "source", "legacy_id"
        )
    )
    return render(
        request,
        "paniers/administration_en_attente.html",
        {
            "attentes": attentes,
            "nb_attentes": len(attentes),
        },
    )


@superuser_requis
@never_cache
@require_http_methods(["GET", "POST"])
def valider_panier_pmb(request, pk: int):
    """Corriger propriétaire et partages proposés puis valider un panier PMB."""
    attente = get_object_or_404(
        PanierPMBEnAttente.objects.select_related("proprietaire_propose"),
        pk=pk,
    )
    if request.method == "POST":
        if not attente.complet:
            form = ValidationPanierPMBForm(attente=attente)
            messages.error(
                request,
                (
                    "Ce panier PMB est incomplet : des références "
                    "d’exemplaires sont introuvables. Il ne peut pas être "
                    "validé en l’état."
                ),
            )
            return render(
                request,
                "paniers/administration_valider.html",
                {
                    "attente": attente,
                    "form": form,
                    "champs_partages": form.champs_partages_pour_gabarit(),
                },
            )
        form = ValidationPanierPMBForm(request.POST, attente=attente)
        if form.is_valid():
            try:
                panier = form.enregistrer()
            except ValidationError as exc:
                form.add_error(None, exc.messages)
            else:
                messages.success(
                    request,
                    f"Le panier « {panier.nom} » a été validé.",
                )
                return redirect("paniers_admin:en_attente")
    else:
        form = ValidationPanierPMBForm(attente=attente)
    return render(
        request,
        "paniers/administration_valider.html",
        {
            "attente": attente,
            "form": form,
            "champs_partages": form.champs_partages_pour_gabarit(),
        },
    )
