"""Pages des prêts proposées dans la gestion des groupes."""

PAGES = (
    {
        "cle": "prets_consultation",
        "libelle": "Prêts (encours, retards et historique)",
        "groupe": "Prêts",
        "vues": (
            "prets:index",
            "prets:retards",
            "prets:adherent",
            "prets:historique",
        ),
        "ordre": 10,
        "description": (
            "Consultation des prêts en cours, des retards et de l'historique "
            "par adhérent (données nominatives de circulation : accès réservé)."
        ),
    },
)

VUES_EXCLUES = ("prets_admin:parametres",)
