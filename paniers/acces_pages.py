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
        "ordre": 30,
        "description": (
            "Créer et gérer ses paniers d'exemplaires, y ajouter ou pointer "
            "des exemplaires (résultats, fiches, scan et inventaire), "
            "sélectionner et déplacer des lignes, et partager ses paniers "
            "avec des comptes, groupes ou sites."
        ),
    },
)

VUES_EXCLUES = (
    "paniers_admin:en_attente",
    "paniers_admin:valider",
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
