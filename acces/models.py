"""Catalogue des pages protégées par les groupes d'accès.

Les lignes de ``PageAcces`` sont synchronisées depuis le registre de code
(``acces.registre``). Les droits effectifs restent les ``auth.Permission``
standards, rattachés au ``ContentType`` de ce modèle et attribués aux
``auth.Group``.
"""
from django.db import models


class PageAcces(models.Model):
    """Page fonctionnelle dont l'accès peut être accordé à un groupe."""

    cle = models.SlugField(
        "clé",
        max_length=90,
        unique=True,
        help_text="Identifiant stable de la page ; la permission Django est page_<clé>.",
    )
    libelle = models.CharField("libellé", max_length=150)
    groupe = models.CharField(
        "regroupement",
        max_length=100,
        help_text="Application ou domaine affiché dans la gestion des groupes.",
    )
    ordre = models.PositiveIntegerField("ordre", default=100)
    description = models.CharField("description", max_length=255, blank=True)

    class Meta:
        verbose_name = "page protégée"
        verbose_name_plural = "pages protégées"
        ordering = ("groupe", "ordre", "libelle", "cle")

    def __str__(self) -> str:
        return f"{self.groupe} — {self.libelle}"
