"""Version du projet et métadonnées affichées dans le pied de page.

La source de vérité est le fichier ``VERSION`` à la racine du dépôt. Il est lu
et validé au premier rendu, puis mis en cache tant que son ``mtime`` ne change
pas : une modification reste visible sans redémarrage. Une valeur absente ou
invalide ne doit jamais casser une page : les gabarits affichent alors un
repli.
"""
import re
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse

from django.conf import settings

# Version sémantique simple : MAJOR.MINOR.PATCH.
FORMAT_VERSION = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")

SCHEMAS_DEPOT_AUTORISES = frozenset({"http", "https"})


@lru_cache(maxsize=8)
def _lire_version_cache(chemin: str, mtime_ns: int) -> str:
    """Lit et valide un fichier de version pour un ``mtime`` donné.

    Le couple (chemin, mtime) sert de clé de cache : le fichier n'est relu que
    s'il a été modifié depuis la dernière lecture.
    """
    try:
        version = Path(chemin).read_text(encoding="utf-8-sig").strip()
    except (OSError, UnicodeDecodeError):
        return ""
    return version if FORMAT_VERSION.fullmatch(version) else ""


def lire_version(chemin=None) -> str:
    """Lit et valide le fichier de version.

    Renvoie ``""`` si le fichier est absent, illisible ou ne respecte pas le
    format attendu. ``utf-8-sig`` tolère un éventuel BOM ajouté par un éditeur.
    Le résultat est mis en cache tant que le fichier n'a pas changé.
    """
    fichier = Path(chemin) if chemin is not None else Path(settings.VERSION_FILE)
    try:
        mtime_ns = fichier.stat().st_mtime_ns
    except OSError:
        return ""
    return _lire_version_cache(str(fichier), mtime_ns)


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
