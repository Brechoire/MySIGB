"""Version du projet et métadonnées affichées dans le pied de page.

La source de vérité est le fichier ``VERSION`` à la racine du dépôt. Il est lu
et validé à chaque rendu (petit fichier) afin qu'une modification soit visible
sans redémarrage. Une valeur absente ou invalide ne doit jamais casser une
page : les gabarits affichent alors un repli.
"""
import re
from pathlib import Path
from urllib.parse import urlparse

from django.conf import settings

# Version sémantique simple : MAJOR.MINOR.PATCH.
FORMAT_VERSION = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")

SCHEMAS_DEPOT_AUTORISES = frozenset({"http", "https"})


def lire_version(chemin=None) -> str:
    """Lit et valide le fichier de version.

    Renvoie ``""`` si le fichier est absent, illisible ou ne respecte pas le
    format attendu. ``utf-8-sig`` tolère un éventuel BOM ajouté par un éditeur.
    """
    fichier = Path(chemin) if chemin is not None else Path(settings.VERSION_FILE)
    try:
        version = fichier.read_text(encoding="utf-8-sig").strip()
    except (OSError, UnicodeDecodeError):
        return ""
    return version if FORMAT_VERSION.fullmatch(version) else ""


def url_depot() -> str:
    """URL du dépôt source, limitée aux schémas http(s).

    Une valeur vide ou dangereuse (``javascript:``, ``data:``, URL relative)
    est ignorée : le lien correspondant n'est pas affiché.
    """
    url = (settings.DEPOT_URL or "").strip().rstrip("/")
    analyse = urlparse(url)
    if analyse.scheme in SCHEMAS_DEPOT_AUTORISES and analyse.netloc:
        return url
    return ""


def version_projet(request):
    """Context processor : version affichée et URL du dépôt."""
    return {
        "version_projet": lire_version(),
        "depot_url": url_depot(),
    }
