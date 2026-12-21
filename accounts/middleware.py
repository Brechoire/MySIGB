"""Garde-fous de connexion.

La SIGB est un outil interne : toutes les pages exigent une connexion
(sauf connexion, déconnexion, robots.txt et l'identification admin), et
toutes les réponses portent ``X-Robots-Tag: noindex, nofollow``.
"""
import posixpath
import re
from urllib.parse import unquote, urlsplit

from django.conf import settings
from django.shortcuts import redirect, render
from django.urls import NoReverseMatch, reverse
from django_ratelimit.core import is_ratelimited


def _est_media_identite(path: str) -> bool:
    """Vrai uniquement pour un fichier réellement sous MEDIA_URL/identite/.

    Normalise le chemin pour qu'une traversée du type
    ``/media/identite/../autre`` ne contourne pas les middlewares.
    """
    prefixe = urlsplit(settings.MEDIA_URL).path.strip("/")
    prefixe = f"/{prefixe}/identite/"
    return posixpath.normpath(unquote(path)).startswith(prefixe)


class ConnexionRequiseMiddleware:
    """Exige une connexion partout + anti-indexation systématique.

    Exemptions : pages de connexion/déconnexion, robots.txt, déclaration
    d'accessibilité, identification admin, fichiers statiques (dev) et médias
    d'identité. Le header ``X-Robots-Tag`` est ajouté à chaque réponse,
    connecté ou non.
    """

    EXEMPTIONS_PREFIXES = ("/admin/login", "/static/")

    def __init__(self, get_response):
        self.get_response = get_response

    def _exempt(self):
        return {
            reverse("accounts:login"),
            reverse("accounts:logout"),
            reverse("robots"),
            reverse("adherents:activation"),
            reverse("home:accessibilite"),
            "/admin/logout/",
        }

    def __call__(self, request):
        if (
            not request.user.is_authenticated
            and request.path not in self._exempt()
            and not request.path.startswith(self.EXEMPTIONS_PREFIXES)
            and not _est_media_identite(request.path)
        ):
            reponse = redirect(f"{settings.LOGIN_URL}?next={request.path}")
            reponse["X-Robots-Tag"] = "noindex, nofollow"
            return reponse
        reponse = self.get_response(request)
        reponse["X-Robots-Tag"] = "noindex, nofollow"
        return reponse


class ForcePasswordChangeMiddleware:
    """Impose le changement de mot de passe quand le compte l'exige.

    Seuls le changement de mot de passe lui-même, la déconnexion et les
    ressources statiques restent accessibles. L'admin Django n'est plus
    exempté en bloc : un staff avec ``force_password_change`` doit d'abord
    changer son mot de passe.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        utilisateur = getattr(request, "user", None)
        if getattr(utilisateur, "is_authenticated", False) and getattr(
            utilisateur, "force_password_change", False
        ):
            autorises = {
                reverse("accounts:password_change"),
                reverse("accounts:password_change_done"),
                reverse("accounts:logout"),
                reverse("admin:logout"),
                reverse("home:accessibilite"),
            }
            if (
                request.path not in autorises
                and not request.path.startswith("/static/")
                and not _est_media_identite(request.path)
            ):
                reponse = redirect("accounts:password_change")
                reponse["X-Robots-Tag"] = "noindex, nofollow"
                return reponse
        return self.get_response(request)


_DUREES_PERIODE = {"s": 1, "m": 60, "h": 3600, "d": 86400}


def _delai_renvoi(taux: str) -> int:
    """Convertit un taux ``N[/M][s|m|h|d]`` en secondes pour ``Retry-After``."""
    correspondance = re.fullmatch(r"\d+/(\d*)([smhd])", (taux or "").strip())
    if not correspondance:
        return 300
    quantite = int(correspondance.group(1)) if correspondance.group(1) else 1
    return quantite * _DUREES_PERIODE[correspondance.group(2)]


class LimitationTentativesMiddleware:
    """Ralentit le brute-force sur les portes d'authentification.

    POST uniquement, clé = adresse IP, seuils configurables
    (``RATELIMIT_CONNEXION``, ``RATELIMIT_MOT_DE_PASSE``, ``RATELIMIT_ADMIN``) :
    au-delà, réponse 429 avec gabarit FR et ``Retry-After``. Le compteur est
    incrémenté avant la vue, y compris pour les tentatives en échec.
    """

    PORTES = (
        ("accounts:login", "RATELIMIT_CONNEXION", "connexion"),
        ("accounts:password_change", "RATELIMIT_MOT_DE_PASSE", "mot-de-passe"),
        ("admin:login", "RATELIMIT_ADMIN", "admin-login"),
    )

    def __init__(self, get_response):
        self.get_response = get_response
        self._chemins = None

    def _resoudre_chemins(self):
        if self._chemins is None:
            chemins = []
            for nom_vue, reglage, groupe in self.PORTES:
                try:
                    chemins.append((reverse(nom_vue), reglage, groupe))
                except NoReverseMatch:
                    continue
            self._chemins = chemins
        return self._chemins

    def __call__(self, request):
        if request.method == "POST":
            for chemin, reglage, groupe in self._resoudre_chemins():
                if request.path == chemin:
                    taux = getattr(settings, reglage, "10/5m")
                    if is_ratelimited(
                        request, group=groupe, key="ip",
                        rate=taux, method="POST", increment=True,
                    ):
                        reponse = render(request, "429.html", status=429)
                        reponse["Retry-After"] = str(_delai_renvoi(taux))
                        reponse["X-Robots-Tag"] = "noindex, nofollow"
                        return reponse
                    break
        return self.get_response(request)
