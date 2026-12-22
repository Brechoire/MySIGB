"""Vues de la circulation des périodiques."""
from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from acces.regles import utilisateur_peut_voir_vue

from .services import (
    PAR_PAGE,
    ErreurCirculation,
    filtrer_documents,
    grouper_documents,
    imprimer_documents,
    lire_filtres,
    retourner_documents,
    scanner_code_barres,
    supprimer_documents,
)


def _pluriel(nombre: int, singulier: str, pluriel: str) -> str:
    return f"{nombre} {singulier if nombre <= 1 else pluriel}"


@never_cache
@require_http_methods(["GET", "POST"])
def circulation(request):
    """Liste, scan, filtres et actions de circulation des périodiques."""
    if request.method == "POST":
        filtres = lire_filtres(request)
        action = request.POST.get("action", "")
        valeurs = request.POST.getlist("selection")
        try:
            if action == "imprimer":
                documents = imprimer_documents(valeurs, filtres)
                return render(
                    request,
                    "periodiques/impression.html",
                    {
                        "documents": documents,
                        "aujourdhui": timezone.localdate(),
                    },
                )
            if action == "retourner":
                retournes, clotures = retourner_documents(valeurs, filtres)
                morceaux = []
                if retournes:
                    morceaux.append(
                        _pluriel(retournes, "bulletin retourné", "bulletins retournés")
                    )
                if clotures:
                    morceaux.append(
                        _pluriel(
                            clotures,
                            "circulation clôturée",
                            "circulations clôturées",
                        )
                    )
                messages.success(request, " ; ".join(morceaux) + ".")
                return redirect("periodiques:circulation")
            if action == "supprimer":
                nombre = supprimer_documents(valeurs, filtres)
                messages.success(
                    request,
                    _pluriel(
                        nombre,
                        "bulletin sans retour supprimé",
                        "bulletins sans retour supprimés",
                    )
                    + ".",
                )
                return redirect("periodiques:circulation")
            raise ErreurCirculation("Action inconnue.")
        except ErreurCirculation as exc:
            messages.error(request, str(exc))
            return redirect("periodiques:circulation")

    filtres = lire_filtres(request)
    documents_qs = filtrer_documents(filtres)
    page = Paginator(documents_qs, PAR_PAGE).get_page(request.GET.get("page"))
    sections = grouper_documents(list(page.object_list))

    code_barres = request.GET.get("cb", "").strip()[:255]
    scan_document = None
    scan_erreur = ""
    if code_barres:
        scan_document = scanner_code_barres(code_barres, filtres)
        if scan_document is None:
            scan_erreur = "Ce document n'est pas en circulation."

    site_impose = next(
        (site for site in filtres.sites if site.pk == filtres.site_impose),
        None,
    )
    return render(
        request,
        "periodiques/circulation.html",
        {
            "filtres": filtres,
            "page": page,
            "sections": sections,
            "site_impose": site_impose,
            "scan_cb": code_barres,
            "scan_document": scan_document,
            "scan_erreur": scan_erreur,
            "peut_voir_notice": utilisateur_peut_voir_vue(
                request.user, "catalogue:notice_detail"
            ),
            "aujourdhui": timezone.localdate(),
        },
    )
