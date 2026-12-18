"""Filtres de présentation pour les types et statuts d'exemplaires.

Les libellés PMB sont normalisés (accents, casse) avant correspondance. Les
règles sont ordonnées du plus spécifique au plus général : « Livre audio » doit
être reconnu avant « Livre ».
"""
import unicodedata
from urllib.parse import urlsplit

from django import template

register = template.Library()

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
