"""Vues du catalogue : consultation, recherche et modification locale."""
from collections import Counter
from urllib.parse import urlencode

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import (
    CharField,
    Count,
    F,
    IntegerField,
    OuterRef,
    Q,
    Subquery,
)
from django.db.models.functions import Coalesce
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.functional import cached_property
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods

from acces.regles import utilisateur_peut_voir_vue
from accounts.models import AffichageCatalogue, Preferences
from prets.models import ParametresRetards

from .autocompletion import suggerer_champ
from .forms import (
    ModifierNoticeForm,
    RechercheAvanceeForm,
    RecherchePeriodiquesForm,
)
from .models import (
    Auteur,
    Exemplaire,
    Notice,
    Section,
    Site,
    StatutExemplaire,
    TypeDocument,
)
from .periodiques import (
    TRIS,
    page_periodiques,
    rechercher_periodiques,
    suggerer_periodiques,
)
from .recherche_avancee import (
    construire_queryset_recherche,
    facettes_notices,
    options_exemplaires,
)
from .services import suggerer_recherche, suggerer_termes

NOTICES_PAR_PAGE = 20
EXEMPLAIRES_PAR_PAGE = 20
TAILLE_PAGE_MAX = 100
TAILLES_PAGE_PROPOSEES = (10, 20, 50)
RELATIONS_EXEMPLAIRE = (
    "notice",
    "bulletin__notice",
    "site",
    "section",
    "statut",
    "type_document",
    "pret_en_cours",
)
MODES_AFFICHAGE = frozenset(choix.value for choix in AffichageCatalogue)


class _PaginatorTotal(Paginator):
    """Paginator dont le total a déjà été compté par la recherche."""

    def __init__(self, object_list, per_page: int, total: int, **kwargs):
        self._total = total
        super().__init__(object_list, per_page, **kwargs)

    @cached_property
    def count(self) -> int:
        return self._total


def _preferences_compte(request, creer=False):
    """Retourne les préférences du compte sans écrire sur un simple GET."""
    if not request.user.is_authenticated:
        return None
    try:
        return request.user.preferences
    except Preferences.DoesNotExist:
        if not creer:
            return None
        preferences, _ = Preferences.objects.get_or_create(compte=request.user)
        return preferences


def _nb_par_page(request, defaut: int) -> int:
    preferences = _preferences_compte(request)
    if preferences is None:
        return defaut
    valeur = getattr(preferences, "nb_per_page_search", 0)
    if not isinstance(valeur, int) or valeur < 1:
        return defaut
    return min(valeur, TAILLE_PAGE_MAX)


def _tailles_page(par_page: int) -> tuple[int, ...]:
    """Choix proposés dans le sélecteur, en conservant la valeur courante."""
    tailles = set(TAILLES_PAGE_PROPOSEES)
    if par_page not in tailles:
        tailles.add(par_page)
    return tuple(sorted(tailles))


def _enregistrer_taille_page(request) -> bool:
    """Enregistre une taille de page autorisée dans les préférences."""
    par_page = (request.POST.get("par_page") or "").strip()
    if not (
        request.user.is_authenticated
        and par_page.isascii()
        and par_page.isdigit()
    ):
        return False
    taille = int(par_page)
    if taille not in TAILLES_PAGE_PROPOSEES:
        return False
    preferences = _preferences_compte(request, creer=True)
    if preferences is None:
        return False
    if preferences.nb_per_page_search != taille:
        preferences.nb_per_page_search = taille
        preferences.save(update_fields=["nb_per_page_search"])
    return True


def _affichage_catalogue(request) -> str:
    """Mode d'affichage mémorisé, avec repli sur le tableau."""
    preferences = _preferences_compte(request)
    if preferences and preferences.affichage_catalogue in MODES_AFFICHAGE:
        return preferences.affichage_catalogue
    return AffichageCatalogue.TABLEAU


def _contexte_situation_exemplaires(request, exemplaires) -> dict[str, object]:
    """Permission Prêts et couleurs de retard pour l'affichage des exemplaires.

    Les exemplaires doivent avoir été chargés avec ``pret_en_cours`` afin
    d'éviter toute requête par ligne. Les paramètres de couleur ne sont lus
    que pour un compte autorisé à consulter les prêts et si un retard est
    effectivement affiché.
    """
    peut_voir_prets = utilisateur_peut_voir_vue(request.user, "prets:index")
    peut_voir_fiche_adherent = peut_voir_prets and utilisateur_peut_voir_vue(
        request.user, "adherents:detail"
    )
    parametres_retards = None
    if peut_voir_prets and any(
        (pret := getattr(exemplaire, "pret_en_cours", None)) is not None
        and pret.est_en_retard
        for exemplaire in exemplaires
    ):
        parametres_retards = ParametresRetards.charger()
    return {
        "peut_voir_prets": peut_voir_prets,
        "peut_voir_fiche_adherent": peut_voir_fiche_adherent,
        "parametres_retards": parametres_retards,
    }


def _redirection_resultats(
    request,
    *,
    url_name="catalogue:index",
    url_args=(),
    conserver_page=True,
    ancre="#resultats",
):
    """Retourne aux résultats après un changement d'affichage ou de taille."""
    parametres = []
    for nom in request.POST:
        if nom in ("csrfmiddlewaretoken", "affichage", "par_page", "page"):
            continue
        for valeur in request.POST.getlist(nom):
            if valeur != "":
                parametres.append((nom, valeur))
    if conserver_page:
        page = (request.POST.get("page") or "").strip()
        if page.isascii() and page.isdigit() and int(page) > 1:
            parametres.append(("page", page))
    url = reverse(url_name, args=url_args)
    if parametres:
        url = f"{url}?{urlencode(parametres)}"
    return redirect(f"{url}{ancre}")


def _libelle_retour(retour_url: str) -> str:
    """Libellé du lien de retour adapté à la page d'origine."""
    if retour_url.startswith(reverse("catalogue:periodiques")):
        return "Retour aux périodiques"
    if retour_url.startswith("/catalogue/auteurs/"):
        return "Retour à la fiche auteur"
    if retour_url.startswith("/catalogue/exemplaires/"):
        return "Retour aux exemplaires"
    if (
        retour_url.startswith("/catalogue/")
        and not retour_url.startswith("/catalogue/?")
        and not retour_url.startswith("/catalogue/#")
    ):
        chemin = retour_url.split("?", 1)[0].split("#", 1)[0].rstrip("/")
        if chemin.split("/")[-1].isdigit():
            return "Retour à la notice"
    return "Retour au catalogue"


def _url_retour_sure(request, defaut):
    """N'accepte qu'un chemin interne du catalogue pour le lien de retour."""
    candidat = (request.GET.get("next") or "").strip()
    if (
        candidat
        and (candidat == "/catalogue/" or candidat.startswith("/catalogue/"))
        and not candidat.startswith("//")
        and url_has_allowed_host_and_scheme(
            candidat,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        )
    ):
        return candidat
    return defaut


def _identifiant_valide(valeur, identifiants):
    """Renvoie l'identifiant entier s'il fait partie des valeurs autorisées."""
    try:
        identifiant = int(valeur)
    except (TypeError, ValueError):
        return None
    return identifiant if identifiant in identifiants else None


def _parametres_barre(request):
    """Paramètres à conserver dans les champs cachés du changement d'affichage."""
    return [
        (nom, valeur)
        for nom, valeurs in request.GET.lists()
        if nom not in ("page", "affichage", "par_page", "csrfmiddlewaretoken")
        for valeur in valeurs
        if valeur != ""
    ]


def _url_sans_criteres(request, parametres):
    copie = request.GET.copy()
    for nom in parametres:
        copie.pop(nom, None)
    copie.pop("page", None)
    query = copie.urlencode()
    url = reverse("catalogue:index")
    return f"{url}?{query}" if query else url


def _annoter_page_notices(page, affichage):
    """Ajoute les compteurs d'exemplaires et le type principal de la page."""
    nb_directs = (
        Exemplaire.objects.filter(notice_id=OuterRef("pk"))
        .order_by()
        .values("notice_id")
        .annotate(n=Count("*"))
        .values("n")
    )
    nb_via_bulletin = (
        Exemplaire.objects.filter(
            bulletin__notice_id=OuterRef("pk"),
            bulletin__isnull=False,
        )
        .filter(Q(notice_id__isnull=True) | ~Q(notice_id=OuterRef("pk")))
        .order_by()
        .values("bulletin__notice_id")
        .annotate(n=Count("*"))
        .values("n")
    )
    type_principal = (
        Exemplaire.objects.filter(
            Q(notice_id=OuterRef("pk"))
            | Q(bulletin__notice_id=OuterRef("pk")),
            type_document__isnull=False,
        )
        .values("type_document__libelle")
        .annotate(n=Count("*"))
        .order_by("-n", "type_document__libelle")
        .values("type_document__libelle")[:1]
    )
    page.object_list = page.object_list.annotate(
        nb_exemplaires=Coalesce(
            Subquery(nb_directs, output_field=IntegerField()), 0
        )
        + Coalesce(
            Subquery(nb_via_bulletin, output_field=IntegerField()), 0
        ),
        type_principal=Subquery(
            type_principal, output_field=CharField()
        ),
    ).prefetch_related("responsabilites__auteur")
    if affichage == AffichageCatalogue.CARTES:
        page.object_list = page.object_list.select_related(
            "editeur_1", "editeur_2", "collection", "sous_collection"
        ).only(
            "id",
            "legacy_notice_id",
            "titre",
            "annee",
            "code",
            "resume",
            "numero_volume",
            "couverture",
            "couverture_url",
            "editeur_1",
            "editeur_1__nom",
            "editeur_2",
            "editeur_2__nom",
            "collection",
            "collection__nom",
            "sous_collection",
            "sous_collection__nom",
        )
    else:
        page.object_list = page.object_list.select_related(
            "serie", "collection", "sous_collection"
        ).only(
            "id",
            "legacy_notice_id",
            "titre",
            "annee",
            "code",
            "numero_volume",
            "serie",
            "serie__nom",
            "collection",
            "collection__nom",
            "sous_collection",
            "sous_collection__nom",
        )


def index(request):
    """Recherche simple et avancée des notices du catalogue."""
    if request.method == "POST":
        affichage = request.POST.get("affichage")
        if request.user.is_authenticated and affichage in MODES_AFFICHAGE:
            preferences = _preferences_compte(request, creer=True)
            if preferences.affichage_catalogue != affichage:
                preferences.affichage_catalogue = affichage
                preferences.save(update_fields=["affichage_catalogue"])
        if _enregistrer_taille_page(request):
            return _redirection_resultats(request, conserver_page=False)
        return _redirection_resultats(request)

    facettes = facettes_notices()
    options = options_exemplaires()
    form = RechercheAvanceeForm(
        request.GET if request.GET else None,
        facettes=facettes,
        options=options,
    )
    affichage = _affichage_catalogue(request)
    par_page = _nb_par_page(request, NOTICES_PAR_PAGE)
    page = None
    correction = None
    suggestions_recherche = []
    criteres_actifs = []
    terme_affiche = ""
    recherche_effectuee = False
    recherche_simple = False
    onglet_actif = form.onglet_actif()

    if request.GET and form.is_valid() and form.a_des_criteres():
        recherche_effectuee = True
        recherche_simple = form.est_recherche_simple()
        if recherche_simple:
            rechercher = form.cleaned_data.get("q") or ""
            terme_affiche = rechercher.strip()
        qs = construire_queryset_recherche(
            form.cleaned_data, form.date_min, form.date_max
        )
        qs = qs.order_by("titre", "legacy_notice_id")
        total = qs.count()
        if recherche_simple and total == 0:
            q = terme_affiche
            recherche_exacte = request.GET.get("exact") == "1"
            suggestions_recherche = suggerer_recherche(q)
            if suggestions_recherche and not recherche_exacte:
                suggestion = suggestions_recherche[0]
                qs_corrige = construire_queryset_recherche(
                    {"q": suggestion.requete}
                ).order_by("titre", "legacy_notice_id")
                total_corrige = qs_corrige.count()
                if total_corrige > 0:
                    qs = qs_corrige
                    total = total_corrige
                    terme_affiche = suggestion.requete
                    correction = {
                        "terme_origine": q,
                        "terme_corrige": suggestion.requete,
                        "autres": suggestions_recherche[1:],
                        "url_recherche_exacte": (
                            f"{reverse('catalogue:index')}?"
                            f"{urlencode({'q': q, 'exact': '1'})}"
                        ),
                    }
                    suggestions_recherche = []
        page = _PaginatorTotal(qs, par_page, total).get_page(
            request.GET.get("page")
        )
        _annoter_page_notices(page, affichage)
        if not recherche_simple:
            criteres_actifs = form.criteres_actifs()
            for critere in criteres_actifs:
                critere["url_suppression"] = _url_sans_criteres(
                    request, critere["parametres"]
                )

    q_saisi = request.GET.get("q", "").strip() if request.GET else ""
    return render(
        request,
        "catalogue/index.html",
        {
            "form": form,
            "page": page,
            "q": q_saisi,
            "affichage": affichage,
            "retour": request.get_full_path(),
            "terme_affiche": terme_affiche,
            "correction": correction,
            "suggestions_recherche": suggestions_recherche,
            "recherche_effectuee": recherche_effectuee,
            "recherche_simple": recherche_simple,
            "criteres_actifs": criteres_actifs,
            "onglet_actif": onglet_actif,
            "date_mode_actif": (
                request.GET.get("date_mode") or "exacte"
            )
            if request.GET
            else "exacte",
            "parametres_recherche": _parametres_barre(request),
            "par_page": par_page,
            "tailles_page": _tailles_page(par_page),
            "action_taille_page": reverse("catalogue:index"),
            "action_affichage": reverse("catalogue:index"),
            "facettes_types": facettes["types"],
            "facettes_statuts": facettes["statuts"],
            "types_coches": set(request.GET.getlist("type_notice"))
            if request.GET
            else set(),
            "statuts_coches": set(request.GET.getlist("statut_notice"))
            if request.GET
            else set(),
        },
    )


@require_GET
@never_cache
def suggestions(request):
    """Retourne jusqu'à huit suggestions pour un champ ou tous champs."""
    q = request.GET.get("q", "").strip()[:100]
    champ = request.GET.get("champ", "").strip()[:50]
    if not champ or champ == "q":
        resultats = suggerer_termes(q)
    else:
        resultats = suggerer_champ(champ, q)
    return JsonResponse({"suggestions": resultats})


@require_GET
@never_cache
def periodiques_suggestions(request):
    champ = request.GET.get("champ", "")
    saisie = request.GET.get("q", "").strip()[:255]
    return JsonResponse({"suggestions": suggerer_periodiques(champ, saisie)})


def periodiques(request):
    if request.method == "POST":
        _enregistrer_taille_page(request)
        return _redirection_resultats(
            request, url_name="catalogue:periodiques", conserver_page=False,
        )
    form = RecherchePeriodiquesForm(request.GET)
    if not form.is_valid() or not any(form.cleaned_data.values()):
        return render(request, "catalogue/periodiques.html", {"form": form})

    tri = request.GET.get("tri", "titre")
    ordre = request.GET.get("ordre", "asc")
    if tri not in TRIS or ordre not in ("asc", "desc"):
        tri, ordre = "titre", "asc"
    par_page = _nb_par_page(request, NOTICES_PAR_PAGE)
    notices = rechercher_periodiques(**form.cleaned_data)
    page = page_periodiques(notices, request.GET.get("page"), par_page, tri, ordre)
    return render(request, "catalogue/periodiques.html", {
        "form": form,
        "page": page,
        "tris": TRIS.items(),
        "tri": tri,
        "ordre": ordre,
        "ordre_inverse": "desc" if ordre == "asc" else "asc",
        "par_page": par_page,
        "tailles_page": _tailles_page(par_page),
        "parametres_recherche": {**form.cleaned_data, "tri": tri, "ordre": ordre}.items(),
        "action_taille_page": reverse("catalogue:periodiques"),
    })


def notice_detail(request, notice_id: int):
    """Fiche d'une notice, de ses auteurs, catégories et exemplaires."""
    notice = get_object_or_404(
        Notice.objects.select_related(
            "editeur_1", "editeur_2", "collection", "sous_collection", "serie"
        ).prefetch_related(
            "responsabilites__auteur",
            "categories",
            "bulletins",
        ),
        legacy_notice_id=notice_id,
    )
    exemplaires = list(
        Exemplaire.objects.filter(
            Q(notice=notice) | Q(bulletin__notice=notice)
        )
        .select_related(
            "site",
            "section",
            "statut",
            "type_document",
            "bulletin",
            "pret_en_cours",
        )
        .order_by("legacy_expl_id")
    )
    responsables = list(notice.responsabilites.all())
    categories = list(notice.categories.all())
    bulletins = list(notice.bulletins.all())
    compteurs_types = Counter(
        exemplaire.type_document.libelle
        for exemplaire in exemplaires
        if exemplaire.type_document and exemplaire.type_document.libelle
    )
    type_principal = (
        min(
            compteurs_types,
            key=lambda libelle: (-compteurs_types[libelle], libelle),
        )
        if compteurs_types
        else ""
    )
    a_contenu_editorial = bool(
        bulletins
        or notice.resume
        or notice.notes_generales
        or notice.notes_contenu
        or notice.lien
    )
    retour_url = _url_retour_sure(request, reverse("catalogue:index"))
    retour_libelle = _libelle_retour(retour_url)
    return render(
        request,
        "catalogue/notice_detail.html",
        {
            "notice": notice,
            "exemplaires": exemplaires,
            "nb_exemplaires": len(exemplaires),
            "type_principal": type_principal,
            "responsabilites": responsables,
            "categories": categories,
            "bulletins": bulletins,
            "a_contenu_editorial": a_contenu_editorial,
            "retour_url": retour_url,
            "retour_libelle": retour_libelle,
            "peut_gerer_paniers": utilisateur_peut_voir_vue(
                request.user, "paniers:index"
            ),
            **_contexte_situation_exemplaires(request, exemplaires),
        },
    )


def _url_notice(notice, retour_url: str) -> str:
    url = reverse(
        "catalogue:notice_detail", args=[notice.legacy_notice_id]
    )
    if retour_url:
        return f"{url}?{urlencode({'next': retour_url})}"
    return url


@never_cache
@require_http_methods(["GET", "POST"])
def notice_modifier(request, notice_id: int):
    """Formulaire de modification locale d'une notice."""
    if not utilisateur_peut_voir_vue(request.user, "catalogue:notice_detail"):
        raise PermissionDenied
    notice = get_object_or_404(Notice, legacy_notice_id=notice_id)
    retour_url = _url_retour_sure(request, reverse("catalogue:index"))
    if request.method == "POST":
        form = ModifierNoticeForm(
            request.POST, request.FILES, instance=notice
        )
        if form.is_valid():
            modifiee = form.has_changed()
            notice = form.save()
            if modifiee:
                messages.success(request, "La notice a été mise à jour.")
            else:
                messages.info(request, "Aucune modification à enregistrer.")
            return redirect(_url_notice(notice, retour_url))
    else:
        form = ModifierNoticeForm(instance=notice)
    return render(
        request,
        "catalogue/notice_modifier.html",
        {
            "notice": notice,
            "form": form,
            "retour_url": retour_url,
        },
    )


def auteur_detail(request, auteur_id: int):
    """Fiche d'un auteur et des notices auxquelles il est rattaché."""
    auteur = get_object_or_404(
        Auteur.objects.select_related("see"), legacy_author_id=auteur_id
    )
    url_args = (auteur.legacy_author_id,)
    if request.method == "POST":
        affichage = request.POST.get("affichage")
        if request.user.is_authenticated and affichage in MODES_AFFICHAGE:
            preferences = _preferences_compte(request, creer=True)
            if preferences.affichage_catalogue != affichage:
                preferences.affichage_catalogue = affichage
                preferences.save(update_fields=["affichage_catalogue"])
        if _enregistrer_taille_page(request):
            return _redirection_resultats(
                request,
                url_name="catalogue:auteur_detail",
                url_args=url_args,
                conserver_page=False,
            )
        return _redirection_resultats(
            request,
            url_name="catalogue:auteur_detail",
            url_args=url_args,
        )

    affichage = _affichage_catalogue(request)
    par_page = _nb_par_page(request, NOTICES_PAR_PAGE)
    notices_qs = (
        Notice.objects.filter(responsabilites__auteur=auteur)
        .order_by("titre", "legacy_notice_id")
        .distinct()
    )
    total = notices_qs.count()
    page = _PaginatorTotal(notices_qs, par_page, total).get_page(
        request.GET.get("page")
    )
    if page.object_list:
        _annoter_page_notices(page, affichage)
    retour_url = _url_retour_sure(request, reverse("catalogue:index"))
    url_auteur = reverse("catalogue:auteur_detail", args=url_args)
    return render(
        request,
        "catalogue/auteur_detail.html",
        {
            "auteur": auteur,
            "page": page,
            "affichage": affichage,
            "retour": request.get_full_path(),
            "retour_url": retour_url,
            "retour_libelle": _libelle_retour(retour_url),
            "parametres_recherche": _parametres_barre(request),
            "par_page": par_page,
            "tailles_page": _tailles_page(par_page),
            "action_taille_page": url_auteur,
            "action_affichage": url_auteur,
        },
    )


def exemplaires(request):
    """Liste paginée des exemplaires avec recherche, filtres et tri."""
    if request.method == "POST":
        _enregistrer_taille_page(request)
        return _redirection_resultats(
            request,
            url_name="catalogue:exemplaires",
            conserver_page=False,
            ancre="",
        )

    q = request.GET.get("q", "").strip()

    sites = list(Site.objects.only("pk", "libelle"))
    sections = list(Section.objects.only("pk", "libelle"))
    types_document = list(TypeDocument.objects.only("pk", "libelle"))
    statuts = list(StatutExemplaire.objects.only("pk", "libelle"))

    filtres = {
        "site": _identifiant_valide(request.GET.get("site"), {site.pk for site in sites}),
        "section": _identifiant_valide(
            request.GET.get("section"), {section.pk for section in sections}
        ),
        "type_doc": _identifiant_valide(
            request.GET.get("type_doc"), {type_doc.pk for type_doc in types_document}
        ),
        "statut": _identifiant_valide(
            request.GET.get("statut"), {statut.pk for statut in statuts}
        ),
    }

    tris = {
        "code": (F("code_barres").asc(nulls_last=True), "legacy_expl_id"),
        "cote": ("cote", "legacy_expl_id"),
        "notice": ("notice__titre", "legacy_expl_id"),
        "site": ("site__libelle", "legacy_expl_id"),
        "type_doc": ("type_document__libelle", "legacy_expl_id"),
        "statut": ("statut__libelle", "legacy_expl_id"),
    }
    tri = request.GET.get("tri", "code")
    if tri not in tris:
        tri = "code"

    exemplaires_qs = Exemplaire.objects.all()
    if q:
        exemplaires_qs = exemplaires_qs.filter(
            Q(code_barres__icontains=q) | Q(cote__icontains=q)
        )
    if filtres["site"]:
        exemplaires_qs = exemplaires_qs.filter(site_id=filtres["site"])
    if filtres["section"]:
        exemplaires_qs = exemplaires_qs.filter(section_id=filtres["section"])
    if filtres["type_doc"]:
        exemplaires_qs = exemplaires_qs.filter(type_document_id=filtres["type_doc"])
    if filtres["statut"]:
        exemplaires_qs = exemplaires_qs.filter(statut_id=filtres["statut"])

    exemplaires_qs = exemplaires_qs.order_by(*tris[tri])
    par_page = _nb_par_page(request, EXEMPLAIRES_PAR_PAGE)
    page = Paginator(exemplaires_qs, par_page).get_page(
        request.GET.get("page")
    )
    # Les tris par libellé ou par titre restent coûteux sur 87 000 lignes :
    # on ne sélectionne d'abord que les identifiants de la page, puis on charge
    # les lignes utiles avec leurs relations.
    identifiants = list(page.object_list.values_list("pk", flat=True))
    lignes = {
        ligne.pk: ligne
        for ligne in Exemplaire.objects.select_related(
            *RELATIONS_EXEMPLAIRE
        ).filter(pk__in=identifiants)
    }
    page.object_list = [lignes[identifiant] for identifiant in identifiants]
    nb_filtres_actifs = sum(valeur is not None for valeur in filtres.values())

    return render(
        request,
        "catalogue/exemplaires.html",
        {
            "page": page,
            "q": q,
            "sites": sites,
            "sections": sections,
            "types_document": types_document,
            "statuts": statuts,
            "filtres": filtres,
            "tri": tri,
            "nb_filtres_actifs": nb_filtres_actifs,
            "parametres_recherche": _parametres_barre(request),
            "par_page": par_page,
            "tailles_page": _tailles_page(par_page),
            "action_taille_page": reverse("catalogue:exemplaires"),
            "peut_gerer_paniers": utilisateur_peut_voir_vue(
                request.user, "paniers:index"
            ),
            **_contexte_situation_exemplaires(request, page.object_list),
        },
    )
