"""Pages d'accueil et techniques : hors contrôle par groupes.

L'accueil reste toujours accessible aux comptes connectés. Les pages
d'administration et l'accessibilité gardent leurs protections propres.
"""

VUES_EXCLUES = (
    "home:index",
    "home:accessibilite",
    "home:administration",
    "robots",
)
