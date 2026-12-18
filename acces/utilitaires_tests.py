"""Aides communes aux tests d'accès (hors découverte automatique)."""
from django.contrib.auth.models import Group, Permission


def donner_acces(compte, *cles: str) -> Group:
    """Place le compte dans un groupe portant les pages demandées.

    Les clés sont celles de ``PageAcces`` (ex. ``catalogue_notices``). Renvoie
    le dernier groupe utilisé, pratique pour tester le nom affiché.
    """
    groupe = None
    for cle in cles:
        permission = Permission.objects.get(
            content_type__app_label="acces",
            codename=f"page_{cle}",
        )
        groupe, _ = Group.objects.get_or_create(name=f"Test {cle}")
        groupe.permissions.add(permission)
        compte.groups.add(groupe)
    return groupe
