"""Pages des paniers proposées dans la gestion des groupes."""

PAGES = (
    {
        "cle": "paniers_consultation",
        "libelle": "Paniers d'exemplaires",
        "groupe": "Catalogue",
        "vues": (
            "paniers:index",
            "paniers:creer",
            "paniers:detail",
            "paniers:modifier",
            "paniers:supprimer",
            "paniers:ajouter_exemplaire",
            "paniers:partages",
            "paniers:ajouter_partage",
            "paniers:modifier_partage",
            "paniers:supprimer_partage",
        ),
        "ordre": 30,
        "description": (
            "Créer et gérer ses paniers d'exemplaires, y ajouter des "
            "exemplaires et partager ses paniers avec des comptes, groupes "
            "ou sites."
        ),
    },
)

PERMISSIONS_TRANSVERSALES = (
    {
        "app_label": "paniers",
        "codename": "modifier_exemplaires_intersites",
        "description": (
            "Étend le droit de modification des exemplaires à tous les sites "
            "du réseau. Le partage d'un panier ne donne jamais ce droit."
        ),
    },
)
