"""Filtres de présentation pour les types et statuts d'exemplaires.

Les libellés PMB sont normalisés (accents, casse) avant correspondance. Les
règles sont ordonnées du plus spécifique au plus général : « Livre audio » doit
être reconnu avant « Livre ».
"""
import unicodedata
from urllib.parse import urlsplit

from django import template

register = template.Library()


@register.filter
def numero_bulletin(valeur):
    """Les numéros PMB peuvent déjà contenir un préfixe ou un libellé."""
    numero = (valeur or "").strip()
    return f"N° {numero}" if numero[:1].isdigit() else numero


TYPE_ICONES = (
    ("periodique", "journal"),
    ("bande-dessinee", "livre-ouvert"),
    ("manga", "livre-ouvert"),
    ("livre audio", "casque"),
    ("lecteur de livre audio", "casque"),
    ("livre cd", "livre"),
    ("livre dvd", "livre"),
    ("cd-rom", "disque"),
    ("cd", "disque"),
    ("dvd", "film"),
    ("k7", "film"),
    ("coffret", "film"),
    ("jeu", "manette"),
    ("objet d'animation", "etincelles"),
    ("liseuse", "liseuse"),
    ("partition", "musique"),
    ("grand caractere", "grand-caractere"),
    ("album", "livre"),
    ("livre", "livre"),
)

STATUTS = (
    ("empruntable", "succes", "coche"),
    ("consultable sur place", "info", "oeil"),
    ("consultable sur demande", "info", "oeil"),
    ("nouveautes", "accent", "etincelles"),
    ("en attente de transfert", "attention", "horloge"),
    ("en transfert", "attention", "camion"),
    ("en reparation", "attention", "outil"),
    ("perdu", "danger", "alerte"),
    ("pilonne", "neutre", "archive"),
    ("non consultable", "danger", "interdit"),
    ("en cours d'import mdn", "neutre", "import"),
    ("a rendre a la mdn", "attention", "retour"),
)


def _normaliser(valeur) -> str:
    texte = unicodedata.normalize("NFKD", str(valeur or ""))
    texte = "".join(caractere for caractere in texte if not unicodedata.combining(caractere))
    return texte.replace("\u00a0", " ").casefold().strip()


def _statut(libelle) -> tuple[str, str]:
    texte = _normaliser(libelle)
    for motif, variante, icone in STATUTS:
        if motif in texte:
            return variante, icone
    return "neutre", "info"


@register.filter
def est_lien_externe(valeur) -> bool:
    """Vrai uniquement pour une URL http(s) absolue avec un hôte."""
    try:
        url = urlsplit(str(valeur or "").strip())
    except ValueError:
        return False
    return url.scheme in ("http", "https") and bool(url.netloc)


@register.filter
def icone_type(libelle) -> str:
    """Renvoie la clé d'icône correspondant à un libellé de type de document."""
    texte = _normaliser(libelle)
    for motif, icone in TYPE_ICONES:
        if motif in texte:
            return icone
    return "fichier"


@register.filter
def icone_statut(libelle) -> str:
    """Renvoie la clé d'icône correspondant à un libellé de statut."""
    return _statut(libelle)[1]


@register.filter
def variante_statut(libelle) -> str:
    """Renvoie la variante visuelle du badge de statut."""
    return _statut(libelle)[0]


@register.simple_tag
def metadonnees_notice(notice) -> list[str]:
    """Compose la ligne secondaire d'une notice (type, série, tome)."""
    elements = []
    if notice.type_principal:
        elements.append(notice.type_principal)
    serie = getattr(notice, "serie", None)
    if getattr(notice, "serie_id", None) and serie and serie.nom:
        elements.append(f"Série {serie.nom}")
    collection = getattr(notice, "collection", None)
    if getattr(notice, "collection_id", None) and collection and collection.nom:
        texte = f"Collection {collection.nom}"
        sous_collection = getattr(notice, "sous_collection", None)
        if (
            getattr(notice, "sous_collection_id", None)
            and sous_collection
            and sous_collection.nom
        ):
            texte += f" ; {sous_collection.nom}"
        elements.append(texte)
    if notice.numero_volume:
        elements.append(f"Tome {notice.numero_volume}")
    return elements


@register.simple_tag
def pages_pagination(page, autour: int = 2) -> list[int | None]:
    """Pages à afficher autour de la page courante (None = ellipse)."""
    nombre = page.paginator.num_pages
    if nombre <= 1:
        return []
    if nombre <= 2 * autour + 3:
        return list(range(1, nombre + 1))
    courante = page.number
    pages = {1, nombre}
    pages.update(
        range(max(1, courante - autour), min(nombre, courante + autour) + 1)
    )
    resultat: list[int | None] = []
    precedente = 0
    for numero in sorted(pages):
        if precedente and numero > precedente + 1:
            resultat.append(None)
        resultat.append(numero)
        precedente = numero
    return resultat
