"""Navigation par modules : onglets du header et sidebar contextuelle.

Chaque module décrit ses onglets et les groupes de sa sidebar. Le context
processor ``navigation`` résout les URLs, filtre les entrées réservées au
staff et expose le tout aux gabarits.
"""
from django.urls import NoReverseMatch, reverse

# Pages d'authentification : pas d'onglets ni de sidebar.
AUTH_VIEW_NAMES = frozenset(
    {
        "accounts:login",
        "accounts:logout",
        "accounts:password_change",
        "accounts:password_change_done",
    }
)

MODULES = (
    {
        "id": "accueil",
        "label": "Accueil",
        "url_name": "home:index",
        "views": ("home:index",),
        "apps": ("home", "accounts"),
        "groupes": (
            {
                "titre": "Tableau de bord",
                "liens": (
                    {
                        "label": "Vue d'ensemble",
                        "url_name": "home:index",
                        "views": ("home:index",),
                    },
                    {
                        "label": "Structures enregistrées",
                        "url_name": "home:index",
                        "fragment": "comptes",
                    },
                    {
                        "label": "Fonctionnalités",
                        "url_name": "home:index",
                        "fragment": "fonctionnalites",
                    },
                ),
            },
            {
                "titre": "Accès rapides",
                "liens": (
                    {
                        "label": "Suivi des travaux",
                        "url_name": "changelog:index",
                    },
                    {
                        "label": "Administration",
                        "url_name": "home:administration",
                        "staff_only": True,
                    },
                ),
            },
        ),
    },
    {
        "id": "catalogue",
        "label": "Catalogue",
        "url_name": "catalogue:index",
        "views": ("catalogue:index", "catalogue:notice_detail"),
        "apps": ("catalogue",),
        "groupes": (
            {
                "titre": "Recherche",
                "liens": (
                    {
                        "label": "Notices",
                        "url_name": "catalogue:index",
                        "views": ("catalogue:index", "catalogue:notice_detail"),
                    },
                    {
                        "label": "Exemplaires",
                        "url_name": "catalogue:exemplaires",
                        "views": ("catalogue:exemplaires",),
                    },
                ),
            },
            {
                "titre": "Documents",
                "liens": (
                    {"label": "Nouvelle notice", "a_venir": True},
                    {"label": "Gestion des avis", "a_venir": True},
                    {"label": "Gestion des tags", "a_venir": True},
                ),
            },
            {
                "titre": "Périodiques",
                "liens": (
                    {"label": "Nouveau périodique", "a_venir": True},
                    {"label": "Bulletinage", "a_venir": True},
                    {"label": "Inscriptions", "a_venir": True},
                    {"label": "Créer une relance", "a_venir": True},
                ),
            },
            {
                "titre": "Panier",
                "liens": ({"label": "Voir le panier", "a_venir": True},),
            },
            {
                "titre": "Collecte",
                "liens": (
                    {"label": "Pointage", "a_venir": True},
                    {"label": "Actions", "a_venir": True},
                ),
            },
            {
                "titre": "Égabrages",
                "liens": (
                    {"label": "Gestion", "a_venir": True},
                    {"label": "Constitution", "a_venir": True},
                ),
            },
            {
                "titre": "Externe",
                "liens": ({"label": "Z39.50", "a_venir": True},),
            },
        ),
    },
    {
        "id": "suivi",
        "label": "Suivi",
        "url_name": "changelog:index",
        "views": ("changelog:index", "changelog:detail"),
        "apps": ("changelog",),
        "groupes": (
            {
                "titre": "Travaux",
                "liens": (
                    {
                        "label": "Vue d'ensemble",
                        "url_name": "changelog:index",
                        "views": ("changelog:index", "changelog:detail"),
                    },
                    {
                        "label": "Dernier plan",
                        "url_name": "changelog:index",
                        "fragment": "dernier",
                    },
                    {
                        "label": "Historique",
                        "url_name": "changelog:index",
                        "fragment": "historique",
                    },
                ),
            },
            {
                "titre": "Outils",
                "liens": (
                    {"label": "Nouveau plan", "a_venir": True},
                    {"label": "Export", "a_venir": True},
                ),
            },
        ),
    },
    {
        "id": "administration",
        "label": "Administration",
        "url_name": "home:administration",
        "views": ("home:administration", "identite:personnalisation"),
        "apps": ("admin", "identite"),
        "staff_only": True,
        "groupes": (
            {
                "titre": "Gestion",
                "liens": (
                    {
                        "label": "Vue d'ensemble",
                        "url_name": "home:administration",
                        "views": ("home:administration",),
                    },
                    {
                        "label": "Personnalisation",
                        "url_name": "identite:personnalisation",
                        "views": ("identite:personnalisation",),
                        "superuser_only": True,
                    },
                    {
                        "label": "Comptes structures",
                        "url_name": "admin:accounts_compte_changelist",
                        "externe": True,
                    },
                    {
                        "label": "Groupes et permissions",
                        "url_name": "admin:auth_group_changelist",
                        "externe": True,
                    },
                ),
            },
            {
                "titre": "Maintenance",
                "liens": (
                    {
                        "label": "Admin Django",
                        "url_name": "admin:index",
                        "externe": True,
                    },
                    {"label": "Import PMB", "a_venir": True},
                ),
            },
        ),
    },
)


def _navigation_vide() -> dict:
    return {
        "modules": [],
        "module_actif": None,
        "module_actif_label": "",
        "sidebar_groupes": [],
        "sidebar_groupes_disponibles": [],
        "sidebar_groupes_a_venir": [],
    }


def _module_actif_id(request) -> str | None:
    if request.resolver_match is None:
        return None
    view_name = request.resolver_match.view_name
    for module in MODULES:
        if view_name in module.get("views", ()):
            return module["id"]
    app_name = request.resolver_match.app_name
    for module in MODULES:
        if app_name in module.get("apps", ()):
            return module["id"]
    return None


def _resoudre_module(module: dict, request, module_actif_id: str | None) -> dict | None:
    if module.get("staff_only") and not request.user.is_staff:
        return None
    if module.get("superuser_only") and not request.user.is_superuser:
        return None
    try:
        url = reverse(module["url_name"])
    except NoReverseMatch:
        return None
    return {
        "id": module["id"],
        "label": module["label"],
        "url": url,
        "actif": module["id"] == module_actif_id,
        "externe": module.get("externe", False),
    }


def _resoudre_lien(lien: dict, request) -> dict | None:
    if lien.get("staff_only") and not request.user.is_staff:
        return None
    if lien.get("superuser_only") and not request.user.is_superuser:
        return None
    if lien.get("a_venir"):
        return {
            "label": lien["label"],
            "url": None,
            "actif": False,
            "a_venir": True,
            "externe": False,
        }
    try:
        url = reverse(lien["url_name"])
    except NoReverseMatch:
        return None
    if lien.get("fragment"):
        url = f"{url}#{lien['fragment']}"
    view_name = request.resolver_match.view_name if request.resolver_match else ""
    return {
        "label": lien["label"],
        "url": url,
        "actif": view_name in lien.get("views", ()),
        "a_venir": False,
        "externe": lien.get("externe", False),
    }


def navigation(request) -> dict:
    """Context processor : modules du header + sidebar du module actif."""
    utilisateur = getattr(request, "user", None)
    if utilisateur is None or not utilisateur.is_authenticated:
        return {"navigation": _navigation_vide()}

    view_name = request.resolver_match.view_name if request.resolver_match else ""
    if view_name in AUTH_VIEW_NAMES:
        return {"navigation": _navigation_vide()}

    module_actif_id = _module_actif_id(request)
    modules = [
        module_resolu
        for module in MODULES
        if (module_resolu := _resoudre_module(module, request, module_actif_id))
    ]
    module_actif = next(
        (module for module in modules if module["actif"]),
        None,
    )

    sidebar_groupes = []
    if module_actif is not None:
        source = next(
            module for module in MODULES if module["id"] == module_actif["id"]
        )
        for groupe in source["groupes"]:
            liens = [
                lien_resolu
                for lien in groupe["liens"]
                if (lien_resolu := _resoudre_lien(lien, request))
            ]
            if not liens:
                continue
            liens_disponibles = [lien for lien in liens if not lien["a_venir"]]
            liens_a_venir = [lien for lien in liens if lien["a_venir"]]
            sidebar_groupes.append(
                {
                    "titre": groupe["titre"],
                    "liens": liens,
                    "liens_disponibles": liens_disponibles,
                    "liens_a_venir": liens_a_venir,
                    "ouvert": any(lien["actif"] for lien in liens_disponibles),
                }
            )

    sidebar_groupes_disponibles = [
        groupe for groupe in sidebar_groupes if groupe["liens_disponibles"]
    ]
    sidebar_groupes_a_venir = [
        groupe for groupe in sidebar_groupes if groupe["liens_a_venir"]
    ]

    return {
        "navigation": {
            "modules": modules,
            "module_actif": module_actif["id"] if module_actif else None,
            "module_actif_label": module_actif["label"] if module_actif else "",
            "sidebar_groupes": sidebar_groupes,
            "sidebar_groupes_disponibles": sidebar_groupes_disponibles,
            "sidebar_groupes_a_venir": sidebar_groupes_a_venir,
        }
    }
