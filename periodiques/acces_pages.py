"""Pages des périodiques proposées dans la gestion des groupes."""

PAGES = (
    {
        "cle": "periodiques_circulation",
        "libelle": "Circulation des périodiques",
        "groupe": "Périodiques",
        "vues": ("periodiques:circulation",),
        "ordre": 10,
        "description": (
            "Consultation et suivi de la circulation des bulletins de "
            "périodiques (destinataires nominatifs : accès réservé)."
        ),
    },
)

VUES_EXCLUES = ()
