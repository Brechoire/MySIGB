"""Pages des adhérents proposées dans la gestion des groupes."""

PAGES = (
    {
        "cle": "adherents_lecteurs",
        "libelle": "Adhérents",
        "groupe": "Adhérents",
        "vues": (
            "adherents:index",
            "adherents:detail",
            "adherents:mediatheques",
            "adherents:suggestions",
        ),
        "ordre": 10,
        "description": (
            "Liste, recherche et consultation des fiches adhérents "
            "(données personnelles : accès restreint)."
        ),
    },
    {
        "cle": "adherents_modification",
        "libelle": "Modification des adhérents",
        "groupe": "Adhérents",
        "vues": ("adherents:modifier",),
        "ordre": 15,
        "description": (
            "Modification des fiches adhérents (données personnelles). "
            "Nécessite également le droit de consulter les adhérents."
        ),
    },
    {
        "cle": "adherents_opac",
        "libelle": "Gestion des mots de passe OPAC",
        "groupe": "Adhérents",
        "vues": ("adherents:gerer_opac",),
        "ordre": 20,
        "description": (
            "Nécessite également les droits de consultation et de modification "
            "des adhérents."
        ),
    },
)

VUES_EXCLUES = ("adherents:activation",)
