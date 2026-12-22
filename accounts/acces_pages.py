"""Authentification et fiches comptes : hors contrôle par groupes."""

VUES_EXCLUES = (
    "accounts:login",
    "accounts:logout",
    "accounts:password_change",
    "accounts:password_change_done",
    "accounts:detail",
    "accounts:couleurs",
    "accounts_admin:localisations",
)
