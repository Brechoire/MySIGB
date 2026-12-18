"""Pages de la gestion des accès : réservées aux superusers, hors catalogue."""

VUES_EXCLUES = (
    "acces:groupes",
    "acces:groupe_detail",
    "acces:groupe_creer",
    "acces:groupe_modifier",
    "acces:groupe_supprimer",
)
