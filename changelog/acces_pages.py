"""Pages du suivi des travaux proposées dans la gestion des groupes."""

PAGES = (
    {
        "cle": "suivi_travaux",
        "libelle": "Suivi des travaux",
        "groupe": "Suivi",
        "vues": ("changelog:index", "changelog:detail"),
        "ordre": 10,
        "description": "Historique des plans et lecture d'un plan.",
    },
)
