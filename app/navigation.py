"""Navigation par modules : onglets du header et sidebar contextuelle.

Chaque module décrit ses onglets et les groupes de sa sidebar. Le context
processor ``navigation`` résout les URLs, applique les règles d'accès aux
pages (``acces.regles``) et expose le tout aux gabarits. Un module n'est
visible que s'il contient au moins une page autorisée ; son onglet mène à la
première page autorisée du module.
"""
from django.urls import NoReverseMatch, reverse

from acces.regles import utilisateur_peut_voir_vues

# Pages d'authentification : pas d'onglets ni de sidebar.
AUTH_VIEW_NAMES = frozenset(
    {
        "accounts:login",
        "accounts:logout",
        "accounts:password_change",
        "accounts:password_change_done",
        "adherents:activation",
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
                        "superuser_only": True,
                    },
                ),
            },
        ),
    },
    {
        "id": "catalogue",
        "label": "Catalogue",
        "url_name": "catalogue:index",
        "views": ("catalogue:index", "catalogue:notice_detail", "catalogue:auteur_detail"),
        "apps": ("catalogue", "paniers"),
        "groupes": (
            {
                "titre": "Recherche",
                "liens": (
                    {
                        "label": "Notices",
                        "url_name": "catalogue:index",
                        "views": ("catalogue:index", "catalogue:notice_detail", "catalogue:auteur_detail"),
                    },
                    {
                        "label": "Exemplaires",
                        "url_name": "catalogue:exemplaires",
                        "views": ("catalogue:exemplaires",),
                    },
                    {
                        "label": "Périodiques",
                        "url_name": "catalogue:periodiques",
                        "views": ("catalogue:periodiques",),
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
                "liens": (
                    {
                        "label": "Voir le panier",
                        "url_name": "paniers:index",
                        "views": (
                            "paniers:index",
                            "paniers:creer",
                            "paniers:detail",
                            "paniers:modifier",
                            "paniers:supprimer",
                            "paniers:ajouter_exemplaire",
                            "paniers:pointer_exemplaire",
                            "paniers:pointer_scan",
                            "paniers:ajouter_scan",
                            "paniers:pointer_lignes",
                            "paniers:depointer_lignes",
                            "paniers:retirer_lignes",
                            "paniers:deplacer_lignes",
                            "paniers:pointer_non_pointes",
                            "paniers:selection_enregistrer",
                            "paniers:selection_effacer",
                            "paniers:reinitialiser_pointages",
                            "paniers:vider",
                            "paniers:partages",
                            "paniers:ajouter_partage",
                            "paniers:modifier_partage",
                            "paniers:supprimer_partage",
                        ),
                    },
                ),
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
        "id": "circulation",
        "label": "Circulation",
        "url_name": "adherents:index",
        "views": ("adherents:index", "adherents:detail"),
        "apps": ("adherents", "prets", "periodiques"),
        "groupes": (
            {
                "titre": "Prêt",
                "liens": (
                    {
                        "label": "Recherche emprunteur",
                        "url_name": "adherents:index",
                        "views": ("adherents:index", "adherents:detail"),
                    },
                    {
                        "label": "Prêts en cours",
                        "url_name": "prets:index",
                        "views": (
                            "prets:index",
                            "prets:adherent",
                            "prets:historique",
                        ),
                    },
                    {
                        "label": "Retards",
                        "url_name": "prets:retards",
                        "views": ("prets:retards",),
                    },
                    {
                        "label": "Médiathèques",
                        "url_name": "adherents:mediatheques",
                        "views": ("adherents:mediatheques",),
                    },
                ),
            },
            {
                "titre": "Périodiques",
                "liens": (
                    {
                        "label": "Circulation des périodiques",
                        "url_name": "periodiques:circulation",
                        "views": ("periodiques:circulation",),
                    },
                ),
            },
            {
                "titre": "Gestion",
                "liens": (
                    {"label": "Nouvel adhérent", "a_venir": True},
                    {"label": "Relances", "a_venir": True},
                ),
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
        "views": (
            "home:administration",
            "identite:personnalisation",
            "accounts_admin:localisations",
            "prets_admin:parametres",
            "paniers_admin:en_attente",
            "paniers_admin:valider",
        ),
        "apps": ("admin", "identite", "acces"),
        "superuser_only": True,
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
                        "label": "Comptes structures",
                        "url_name": "admin:accounts_compte_changelist",
                        "externe": True,
                        "superuser_only": True,
                    },
                    {
                        "label": "Groupes et permissions",
                        "url_name": "acces:groupes",
                        "views": (
                            "acces:groupes",
                            "acces:groupe_detail",
                            "acces:groupe_creer",
                            "acces:groupe_modifier",
                            "acces:groupe_supprimer",
                        ),
                        "superuser_only": True,
                    },
                    {
                        "label": "Localisations des comptes",
                        "url_name": "accounts_admin:localisations",
                        "views": ("accounts_admin:localisations",),
                        "superuser_only": True,
                    },
                    {
                        "label": "Paniers PMB en attente",
                        "url_name": "paniers_admin:en_attente",
                        "views": (
                            "paniers_admin:en_attente",
                            "paniers_admin:valider",
                        ),
                        "superuser_only": True,
                    },
                    {
                        "label": "Paramètres des retards",
                        "url_name": "prets_admin:parametres",
                        "views": ("prets_admin:parametres",),
                        "superuser_only": True,
                    },
                    {
                        "label": "Personnalisation",
                        "url_name": "identite:personnalisation",
                        "views": ("identite:personnalisation",),
                        "superuser_only": True,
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
                        "superuser_only": True,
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


def _module_autorise(module: dict, request) -> bool:
    if module.get("superuser_only") and not request.user.is_superuser:
        return False
    return True


def _lien_autorise(lien: dict, request) -> bool:
    if lien.get("superuser_only") and not request.user.is_superuser:
        return False
    if lien.get("a_venir"):
        return True
    if lien.get("externe"):
        # Les liens externes mènent à l'admin Django, réservé aux superusers.
        return request.user.is_superuser
    vues = lien.get("views") or (lien["url_name"],)
    return utilisateur_peut_voir_vues(request.user, vues)


def _resoudre_lien(lien: dict, request) -> dict | None:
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


def _resoudre_groupes(module: dict, request) -> list[dict]:
    groupes = []
    for groupe in module["groupes"]:
        liens = []
        for lien in groupe["liens"]:
            if not _lien_autorise(lien, request):
                continue
            lien_resolu = _resoudre_lien(lien, request)
            if lien_resolu is not None:
                liens.append(lien_resolu)
        if not liens:
            continue
        liens_disponibles = [lien for lien in liens if not lien["a_venir"]]
        liens_a_venir = [lien for lien in liens if lien["a_venir"]]
        groupes.append(
            {
                "titre": groupe["titre"],
                "liens": liens,
                "liens_disponibles": liens_disponibles,
                "liens_a_venir": liens_a_venir,
                "ouvert": any(lien["actif"] for lien in liens_disponibles),
            }
        )
    return groupes


def navigation(request) -> dict:
    """Context processor : modules du header + sidebar du module actif."""
    utilisateur = getattr(request, "user", None)
    if (
        utilisateur is None
        or not utilisateur.is_authenticated
        or not utilisateur.is_active
    ):
        return {"navigation": _navigation_vide()}

    view_name = request.resolver_match.view_name if request.resolver_match else ""
    if view_name in AUTH_VIEW_NAMES:
        return {"navigation": _navigation_vide()}

    module_actif_id = _module_actif_id(request)
    orange = "circulation" if utilisateur.inverser_couleurs else "catalogue"
    modules = []
    groupes_par_module = {}
    for module in MODULES:
        if not _module_autorise(module, request):
            continue
        groupes = _resoudre_groupes(module, request)
        liens_disponibles = [
            lien
            for groupe in groupes
            for lien in groupe["liens_disponibles"]
        ]
        if not liens_disponibles:
            continue
        # L'onglet mène à la première page réellement autorisée du module
        # (ex. Exemplaires seul -> /catalogue/exemplaires/).
        url_module = liens_disponibles[0]["url"]
        modules.append(
            {
                "id": module["id"],
                "orange": module["id"] == orange,
                "rouge": module["id"] == "administration",
                "label": module["label"],
                "url": url_module,
                "actif": module["id"] == module_actif_id,
                "externe": module.get("externe", False),
            }
        )
        groupes_par_module[module["id"]] = groupes

    module_actif = next((module for module in modules if module["actif"]), None)
    sidebar_groupes = (
        groupes_par_module.get(module_actif["id"], []) if module_actif else []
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
            "orange": module_actif_id == orange,
            "rouge": module_actif_id == "administration",
            "module_actif": module_actif["id"] if module_actif else None,
            "module_actif_label": module_actif["label"] if module_actif else "",
            "sidebar_groupes": sidebar_groupes,
            "sidebar_groupes_disponibles": sidebar_groupes_disponibles,
            "sidebar_groupes_a_venir": sidebar_groupes_a_venir,
        }
    }
