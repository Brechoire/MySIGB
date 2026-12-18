"""Registre des pages protégées, découvertes depuis le URLconf.

Chaque app peut préciser ses pages dans un module optionnel ``acces_pages.py`` :

- ``PAGES`` : déclarations de pages (plusieurs vues peuvent partager un même
  droit, par exemple la liste et la fiche d'une notice) ;
- ``VUES_EXCLUES`` : vues qui restent hors du contrôle par groupes (pages
  publiques, authentification, administration technique).

Toute vue nommée qui n'est ni déclarée ni exclue devient automatiquement une
page accordable (une page par vue). Les vues non nommées échouent en refus.
"""
from __future__ import annotations

import hashlib
import importlib
import re
from collections.abc import Mapping
from dataclasses import dataclass
from functools import lru_cache

from django.apps import apps
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.signals import setting_changed
from django.urls import URLPattern, URLResolver, get_resolver

PREFIXE_CODENAME = "page_"
LONGUEUR_MAX_CODENAME = 100
LONGUEUR_MAX_CLE = LONGUEUR_MAX_CODENAME - len(PREFIXE_CODENAME)
CLE_VALIDE = re.compile(r"^[a-z][a-z0-9_]*$")
LIBELLES_AUTOMATIQUES = {
    "index": "Page principale",
    "detail": "Détail",
}


@dataclass(frozen=True)
class PageCatalogue:
    """Description en code d'une page protégée."""

    cle: str
    libelle: str
    groupe: str
    vues: tuple[str, ...]
    ordre: int = 100
    description: str = ""


@dataclass(frozen=True)
class Catalogue:
    """Instantané validé du registre pour un URLconf donné."""

    pages: tuple[PageCatalogue, ...]
    par_vue: Mapping[str, PageCatalogue]
    exclusions: frozenset[str]
    vues_connues: frozenset[str]


def codename_permission(cle: str) -> str:
    """Codename Django associé à une clé de page."""
    return f"{PREFIXE_CODENAME}{cle}"


def permission_requise(page: PageCatalogue) -> str:
    """Chaîne ``app.codename`` utilisable avec ``user.has_perm``."""
    return f"acces.{codename_permission(page.cle)}"


def _namespace(vue: str) -> str:
    return vue.rsplit(":", 1)[0] if ":" in vue else ""


def _nom_route(vue: str) -> str:
    return vue.rsplit(":", 1)[-1]


def _libelle_groupe(namespace: str) -> str:
    """Libellé lisible d'un regroupement pour les pages automatiques."""
    if not namespace:
        return "Application"
    premier = namespace.split(":")[0]
    for config in apps.get_app_configs():
        if config.label == premier or config.name == premier:
            return str(config.verbose_name).strip().capitalize() or premier
    return namespace.replace(":", " / ").replace("_", " ").capitalize()


def _collecter_vues(urlconf) -> list[str]:
    """Vues nommées du URLconf, hors namespace ``admin`` de Django."""
    vues: list[str] = []

    def parcourir(resolver, prefixe: str) -> None:
        for motif in resolver.url_patterns:
            if isinstance(motif, URLResolver):
                if motif.namespace == "admin":
                    continue
                namespace = motif.namespace
                if prefixe and namespace:
                    nouveau_prefixe = f"{prefixe}:{namespace}"
                else:
                    nouveau_prefixe = namespace or prefixe
                parcourir(motif, nouveau_prefixe)
            elif isinstance(motif, URLPattern) and motif.name:
                nom = f"{prefixe}:{motif.name}" if prefixe else motif.name
                vues.append(nom)

    parcourir(get_resolver(urlconf), "")
    return list(dict.fromkeys(vues))


def _charger_declarations():
    """Importe les modules ``<app>.acces_pages`` des apps installées."""
    declarations: list[tuple[object, dict]] = []
    exclusions: set[str] = set()
    for config in apps.get_app_configs():
        nom_module = f"{config.name}.acces_pages"
        try:
            module = importlib.import_module(nom_module)
        except ModuleNotFoundError as exc:
            if exc.name == nom_module:
                continue
            raise
        for declaration in getattr(module, "PAGES", ()):
            declarations.append((config, declaration))
        exclusions.update(str(vue) for vue in getattr(module, "VUES_EXCLUES", ()))
    return declarations, exclusions


def _entier_positif(valeur, defaut: int, contexte: str) -> int:
    if valeur is None:
        return defaut
    if isinstance(valeur, bool):
        raise ImproperlyConfigured(f"{contexte} : l'ordre doit être un entier positif.")
    try:
        resultat = int(valeur)
    except (TypeError, ValueError) as exc:
        raise ImproperlyConfigured(
            f"{contexte} : l'ordre doit être un entier positif."
        ) from exc
    if resultat < 0:
        raise ImproperlyConfigured(f"{contexte} : l'ordre doit être un entier positif.")
    return resultat


def _valider_cle(cle: str, contexte: str) -> None:
    if not CLE_VALIDE.fullmatch(cle):
        raise ImproperlyConfigured(
            f"{contexte} : la clé « {cle} » doit être en minuscules, "
            "commencer par une lettre et ne contenir que lettres, chiffres et « _ »."
        )
    if len(codename_permission(cle)) > LONGUEUR_MAX_CODENAME:
        raise ImproperlyConfigured(
            f"{contexte} : la clé « {cle} » est trop longue "
            f"({LONGUEUR_MAX_CODENAME} caractères maximum avec le préfixe)."
        )


def _cle_automatique(vue: str, cles_existantes: set[str]) -> str:
    """Clé stable et valide dérivée du nom de vue, sans collision."""
    brut = re.sub(r"[^a-z0-9]+", "_", vue.lower()).strip("_")
    if not brut:
        brut = "page"
    base = f"auto_{brut}"
    if len(base) > LONGUEUR_MAX_CLE:
        empreinte = hashlib.sha1(vue.encode("utf-8")).hexdigest()[:8]
        base = f"{base[: LONGUEUR_MAX_CLE - 9]}_{empreinte}"
    cle = base
    if cle in cles_existantes:
        empreinte = hashlib.sha1(vue.encode("utf-8")).hexdigest()[:8]
        cle = f"{base[: LONGUEUR_MAX_CLE - 9]}_{empreinte}"
    compteur = 2
    while cle in cles_existantes:
        suffixe = f"_{compteur}"
        cle = f"{base[: LONGUEUR_MAX_CLE - len(suffixe)]}{suffixe}"
        compteur += 1
    return cle


def _construire_catalogue(urlconf: str) -> Catalogue:
    vues_connues = _collecter_vues(urlconf)
    vues_autorisees = set(vues_connues)
    declarations, exclusions = _charger_declarations()

    # Les exclusions doivent désigner des vues réelles : une faute de frappe
    # ne doit pas ouvrir silencieusement une page ou masquer un droit.
    for vue in sorted(exclusions):
        if vue not in vues_autorisees:
            raise ImproperlyConfigured(
                f"La vue exclue « {vue} » est introuvable dans l'URLconf."
            )

    pages: list[PageCatalogue] = []
    cles_utilisees: set[str] = set()
    vues_couvertes: dict[str, str] = {}

    for config, declaration in declarations:
        contexte = f"Page déclarée dans {config.name}.acces_pages"
        if not isinstance(declaration, dict):
            raise ImproperlyConfigured(f"{contexte} : une déclaration doit être un dictionnaire.")
        cle = str(declaration.get("cle", "")).strip()
        if not cle:
            raise ImproperlyConfigured(f"{contexte} : la clé « cle » est obligatoire.")
        _valider_cle(cle, f"{contexte} (« {cle} »)")
        if cle in cles_utilisees:
            raise ImproperlyConfigured(f"{contexte} : la clé « {cle} » est déjà utilisée.")

        vues_brutes = declaration.get("vues")
        if isinstance(vues_brutes, str) or not vues_brutes:
            raise ImproperlyConfigured(
                f"{contexte} (« {cle} ») : « vues » doit être une séquence non vide."
            )
        vues = tuple(str(vue) for vue in vues_brutes)
        if len(set(vues)) != len(vues):
            raise ImproperlyConfigured(
                f"{contexte} (« {cle} ») : une vue est déclarée plusieurs fois."
            )
        for vue in vues:
            if vue in exclusions:
                raise ImproperlyConfigured(
                    f"{contexte} (« {cle} ») : la vue « {vue} » est aussi dans VUES_EXCLUES."
                )
            if vue not in vues_autorisees:
                raise ImproperlyConfigured(
                    f"{contexte} (« {cle} ») : la vue « {vue} » est introuvable dans l'URLconf."
                )
            if vue in vues_couvertes:
                raise ImproperlyConfigured(
                    f"{contexte} (« {cle} ») : la vue « {vue} » appartient déjà "
                    f"à la page « {vues_couvertes[vue]} »."
                )
            vues_couvertes[vue] = cle

        libelle = str(declaration.get("libelle", "")).strip()
        if not libelle:
            raise ImproperlyConfigured(
                f"{contexte} (« {cle} ») : le libellé « libelle » est obligatoire."
            )
        groupe = str(
            declaration.get("groupe") or _libelle_groupe(_namespace(vues[0]))
        ).strip()
        if not groupe:
            raise ImproperlyConfigured(
                f"{contexte} (« {cle} ») : le regroupement « groupe » est obligatoire."
            )
        ordre = _entier_positif(declaration.get("ordre"), 100, f"{contexte} (« {cle} »)")
        description = str(declaration.get("description", "")).strip()
        pages.append(
            PageCatalogue(
                cle=cle,
                libelle=libelle,
                groupe=groupe,
                vues=vues,
                ordre=ordre,
                description=description,
            )
        )
        cles_utilisees.add(cle)

    # Découverte automatique : toute vue nommée non déclarée et non exclue.
    for vue in vues_connues:
        if vue in exclusions or vue in vues_couvertes:
            continue
        cle = _cle_automatique(vue, cles_utilisees)
        namespace = _namespace(vue)
        route = _nom_route(vue)
        libelle = LIBELLES_AUTOMATIQUES.get(
            route, route.replace("_", " ").capitalize() or "Page"
        )
        pages.append(
            PageCatalogue(
                cle=cle,
                libelle=libelle,
                groupe=_libelle_groupe(namespace),
                vues=(vue,),
                ordre=1000,
                description=f"Route {vue}.",
            )
        )
        cles_utilisees.add(cle)
        vues_couvertes[vue] = cle

    pages.sort(key=lambda page: (page.groupe.casefold(), page.ordre, page.libelle.casefold(), page.cle))
    par_vue = {vue: page for page in pages for vue in page.vues}
    return Catalogue(
        pages=tuple(pages),
        par_vue=par_vue,
        exclusions=frozenset(exclusions),
        vues_connues=frozenset(vues_connues),
    )


@lru_cache(maxsize=8)
def _catalogue_en_cache(urlconf: str) -> Catalogue:
    return _construire_catalogue(urlconf)


def obtenir_catalogue(urlconf: str | None = None) -> Catalogue:
    """Catalogue validé pour l'URLconf courante (ou celle fournie)."""
    return _catalogue_en_cache(urlconf or settings.ROOT_URLCONF)


def vider_cache() -> None:
    """Oublie les catalogues calculés (tests, rechargement d'URLconf)."""
    _catalogue_en_cache.cache_clear()


def est_exclue(view_name: str | None, catalogue: Catalogue | None = None) -> bool:
    """Vrai si la vue échappe au contrôle par groupes."""
    if not view_name:
        return False
    if view_name == "admin" or view_name.startswith("admin:"):
        return True
    catalogue = catalogue or obtenir_catalogue()
    return view_name in catalogue.exclusions


def page_pour_vue(view_name: str | None) -> PageCatalogue | None:
    """Page protégée qui couvre une vue, ou ``None``."""
    if not view_name:
        return None
    return obtenir_catalogue().par_vue.get(view_name)


def _sur_changement_reglage(setting, **kwargs) -> None:
    if setting in {"ROOT_URLCONF", "INSTALLED_APPS"}:
        vider_cache()


setting_changed.connect(
    _sur_changement_reglage,
    dispatch_uid="acces.registre.changement_reglage",
)
