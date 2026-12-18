"""Synchronisation du catalogue de pages et permissions Django associées."""
from __future__ import annotations

from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from django.db import transaction

from accounts.models import Compte

from .models import PageAcces
from .registre import (
    PREFIXE_CODENAME,
    codename_permission,
    obtenir_catalogue,
)


def content_type_pages() -> ContentType:
    """ContentType qui porte les permissions de pages."""
    return ContentType.objects.get_for_model(PageAcces)


def permissions_pages_qs():
    """Permissions gérées par l'app ``acces`` (hors permissions du modèle)."""
    return Permission.objects.filter(
        content_type=content_type_pages(),
        codename__startswith=PREFIXE_CODENAME,
    )


def synchroniser_pages() -> None:
    """Aligne les lignes ``PageAcces`` et permissions sur le registre courant.

    Idempotent. Les permissions gérées devenues obsolètes sont supprimées
    (les groupes perdent alors ce droit) ; les permissions étrangères au
    catalogue, y compris celles du modèle ``PageAcces``, sont préservées.
    """
    catalogue = obtenir_catalogue()
    type_contenu = content_type_pages()
    pages = catalogue.pages
    cles = [page.cle for page in pages]
    codenames = [codename_permission(page.cle) for page in pages]

    with transaction.atomic():
        # Verrouille les lignes existantes pour éviter deux synchronisations
        # concurrentes sur le même catalogue (no-op sur SQLite, utile ailleurs).
        existantes = {page.cle: page for page in PageAcces.objects.select_for_update()}
        for page in pages:
            if page.cle in existantes:
                objet = existantes[page.cle]
                objet.libelle = page.libelle
                objet.groupe = page.groupe
                objet.ordre = page.ordre
                objet.description = page.description
                objet.save(
                    update_fields=["libelle", "groupe", "ordre", "description"]
                )
            else:
                PageAcces.objects.create(
                    cle=page.cle,
                    libelle=page.libelle,
                    groupe=page.groupe,
                    ordre=page.ordre,
                    description=page.description,
                )
        PageAcces.objects.exclude(cle__in=cles).delete()

        Permission.objects.filter(
            content_type=type_contenu,
            codename__startswith=PREFIXE_CODENAME,
        ).exclude(codename__in=codenames).delete()

        for page in pages:
            Permission.objects.update_or_create(
                content_type=type_contenu,
                codename=codename_permission(page.cle),
                defaults={
                    "name": f"Accès à la page {page.libelle} ({page.groupe})",
                },
            )


def charger_sections_pages() -> list[dict]:
    """Sections de pages prêtes pour les cases à cocher de l'interface.

    À appeler après ``synchroniser_pages()``. Chaque section regroupe les
    pages d'une même application ; chaque entrée porte la page et sa
    permission Django.
    """
    permissions = {
        permission.codename: permission
        for permission in permissions_pages_qs().select_related("content_type")
    }
    sections: list[dict] = []
    section_courante: dict | None = None
    for page in PageAcces.objects.all():
        permission = permissions.get(codename_permission(page.cle))
        if permission is None:
            continue
        if section_courante is None or section_courante["groupe"] != page.groupe:
            section_courante = {"groupe": page.groupe, "pages": []}
            sections.append(section_courante)
        section_courante["pages"].append({"page": page, "permission": permission})
    return sections


def comptes_membres_disponibles() -> list[Compte]:
    """Comptes pouvant être membres d'un groupe (hors superusers)."""
    return list(
        Compte.objects.filter(is_superuser=False)
        .only("id", "username", "first_name", "last_name", "is_active")
        .order_by("username")
    )


def groupes_ordonnes():
    """Groupes triés par nom sans tenir compte de la casse."""
    from django.db.models.functions import Lower

    return Group.objects.order_by(Lower("name"), "name")
