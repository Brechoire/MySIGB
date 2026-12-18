"""Pages du catalogue proposées dans la gestion des groupes."""

PAGES = (
    {
        "cle": "catalogue_notices",
        "libelle": "Notices",
        "groupe": "Catalogue",
        "vues": ("catalogue:index", "catalogue:notice_detail", "catalogue:suggestions"),
        "ordre": 10,
        "description": "Recherche des notices et consultation d'une fiche.",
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
