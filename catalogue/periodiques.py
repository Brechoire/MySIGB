"""Recherche des titres de périodiques PMB et synthèse des bulletins."""
from django.core.paginator import Paginator
from django.db.models import Count, F, OuterRef, Subquery, Value
from django.db.models.functions import Coalesce, NullIf, Replace, Upper

from .autocompletion import MAX_SUGGESTIONS_CHAMP
from .models import Bulletin, Notice
from .services import rechercher_notices

SEPARATEURS_ISSN = " -.\u00a0\u202f"
TRIS = {
    "titre": "Titre",
    "issn": "ISSN",
    "numeros": "Numéros",
    "date": "Dernier numéro daté",
}


def _code_normalise():
    code = Upper(F("code"))
    for separateur in SEPARATEURS_ISSN:
        code = Replace(code, Value(separateur), Value(""))
    return NullIf(code, Value(""))


def _par_issn(notices, issn):
    # Les anciens codes PMB peuvent être incomplets ou non standard.
    cle = issn.upper().translate(str.maketrans("", "", SEPARATEURS_ISSN))
    if not cle:
        return notices.none()
    return notices.alias(issn_normalise=_code_normalise()).filter(issn_normalise__contains=cle)


def rechercher_periodiques(titre="", issn=""):
    notices = Notice.objects.all()
    if titre:
        notices, _ = rechercher_notices(titre, titres_seuls=True)
    notices = notices.filter(niveau_biblio="s")
    if issn:
        notices = _par_issn(notices, issn)
    return notices.order_by("titre", "legacy_notice_id")


def page_periodiques(notices, numero, taille, tri="titre", ordre="asc"):
    """Trier tous les titres, puis compléter uniquement les lignes de la page."""
    bulletins = Bulletin.objects.filter(notice_id=OuterRef("pk"))
    total = bulletins.order_by().values("notice_id").annotate(n=Count("*"))
    dernier = bulletins.filter(date__isnull=False).order_by("-date", "-legacy_bulletin_id")
    annotations = {
        "nb_numeros": Coalesce(Subquery(total.values("n")), 0),
        "dernier_numero": Subquery(dernier.values("numero")[:1]),
        "derniere_date": Subquery(dernier.values("date")[:1]),
    }
    if tri in ("numeros", "date"):
        champ = "nb_numeros" if tri == "numeros" else "derniere_date"
        notices = notices.annotate(**{champ: annotations.pop(champ)})
        cle = F(champ)
    elif tri == "issn":
        cle = _code_normalise()
    else:
        cle = F("titre")
    direction = cle.desc if ordre == "desc" else cle.asc
    notices = notices.order_by(direction(nulls_last=True), "legacy_notice_id")
    page = Paginator(notices, taille).get_page(numero)
    page.object_list = page.object_list.only("legacy_notice_id", "titre", "code").annotate(
        **annotations
    )
    return page


def suggerer_periodiques(champ, saisie):
    if len(saisie) < 2 or champ not in ("titre", "issn"):
        return []
    colonne = "titre" if champ == "titre" else "code"
    valeurs = (
        rechercher_periodiques(**{champ: saisie})
        .exclude(**{colonne: ""})
        .order_by(colonne)
        .values_list(colonne, flat=True)
        .distinct()
    )
    return list(valeurs[:MAX_SUGGESTIONS_CHAMP])
