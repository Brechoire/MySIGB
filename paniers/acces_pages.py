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
        ),
        "ordre": 30,
        "description": (
            "Créer, consulter, modifier et supprimer ses paniers privés "
            "d'exemplaires, et y ajouter des exemplaires depuis le catalogue."
        ),
    },
)
