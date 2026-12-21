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
        "cle": "catalogue_exemplaires",
        "libelle": "Exemplaires",
        "groupe": "Catalogue",
        "vues": ("catalogue:exemplaires",),
        "ordre": 20,
        "description": "Liste, filtres et recherche des exemplaires.",
    },
)
