"""Vues de consultation du catalogue (lecture seule)."""
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, render

from .models import Exemplaire, Notice


def index(request):
    """Liste paginée des notices avec recherche simple."""
    q = request.GET.get("q", "").strip()
    notices = (
        Notice.objects.annotate(nb_exemplaires=Count("exemplaires"))
        .order_by("titre")
        .prefetch_related("responsabilites__auteur")
    )
    if q:
        notices = notices.filter(
            Q(titre__icontains=q) | Q(titre_complement__icontains=q) | Q(code__icontains=q)
        )
    page = Paginator(notices, 20).get_page(request.GET.get("page"))
    return render(request, "catalogue/index.html", {"page": page, "q": q})


def notice_detail(request, notice_id: int):
    """Fiche d'une notice, de ses auteurs, catégories et exemplaires."""
    notice = get_object_or_404(
        Notice.objects.select_related(
            "editeur_1", "editeur_2", "collection", "sous_collection", "titre_parent"
        ).prefetch_related(
            "responsabilites__auteur",
            "categories",
            "bulletins",
            "exemplaires__site",
            "exemplaires__section",
            "exemplaires__statut",
            "exemplaires__type_document",
            "exemplaires__code_stat",
        ),
        legacy_notice_id=notice_id,
    )
    return render(request, "catalogue/notice_detail.html", {"notice": notice})


def exemplaires(request):
    """Liste paginée des exemplaires avec recherche par code-barres ou cote."""
    q = request.GET.get("q", "").strip()
    exemplaires_qs = Exemplaire.objects.select_related(
        "notice", "site", "section", "statut", "type_document"
    )
    if q:
        exemplaires_qs = exemplaires_qs.filter(
            Q(code_barres__icontains=q) | Q(cote__icontains=q)
        )
    page = Paginator(exemplaires_qs, 20).get_page(request.GET.get("page"))
    return render(request, "catalogue/exemplaires.html", {"page": page, "q": q})
