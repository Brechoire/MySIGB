"""Pages du catalogue proposées dans la gestion des groupes."""

PAGES = (
    {
        "cle": "catalogue_notices",
        "libelle": "Notices",
        "groupe": "Catalogue",
        "vues": (
            "catalogue:index",
            "catalogue:notice_detail",
            "catalogue:auteur_detail",
            "catalogue:suggestions",
            "catalogue:periodiques",
            "catalogue:periodiques_suggestions",
        ),
        "ordre": 10,
        "description": "Recherche des notices et consultation des fiches, y compris les périodiques et les auteurs.",
    },
    {
        "cle": "catalogue_modification",
        "libelle": "Modification des notices",
        "groupe": "Catalogue",
        "vues": ("catalogue:notice_modifier",),
        "ordre": 15,
        "description": (
            "Modification locale des notices et de leur couverture. "
            "Nécessite également le droit de consulter les notices."
        ),
    },
    {
        "cle": "catalogue_exemplaires",
        "libelle": "Exemplaires",
        "groupe": "Catalogue",
        "vues": ("catalogue:exemplaires",),
        "ordre": 20,
        "description": "Liste, filtres et recherche des exemplaires.",
    },
)
