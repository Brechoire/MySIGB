"""Paniers privés d'exemplaires.

Les clés locales (``id``) sont distinctes des identifiants PMB, portés par les
modèles du catalogue. Chaque type de panier possède sa propre table de lignes
reliée à une vraie clé étrangère ; la concordance du type est vérifiée à
chaque écriture d'une ligne. La provenance PMB des paniers sera prise en
charge séparément lors de la reprise des paniers (lot 4).
"""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class TypePanier(models.TextChoices):
    """Types de paniers livrés. Seul le type exemplaires existe en phase 1."""

    EXEMPLAIRES = "exemplaires", "Exemplaires"


class Panier(models.Model):
    """Panier privé appartenant à un compte agent."""

    type = models.CharField(
        "type",
        max_length=20,
        choices=TypePanier.choices,
        default=TypePanier.EXEMPLAIRES,
        help_text="Type des éléments contenus dans le panier.",
    )
    proprietaire = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="paniers",
        verbose_name="propriétaire",
    )
    nom = models.CharField("nom", max_length=255)
    commentaire = models.TextField("commentaire", blank=True, default="")
    cree_le = models.DateTimeField("créé le", auto_now_add=True)
    modifie_le = models.DateTimeField("modifié le", auto_now=True)

    class Meta:
        verbose_name = "panier"
        verbose_name_plural = "paniers"
        ordering = ["-modifie_le", "-pk"]
        constraints = [
            models.CheckConstraint(
                condition=Q(type__in=TypePanier.values),
                name="panier_type_livre",
            ),
        ]
        indexes = [
            models.Index(
                fields=["proprietaire", "-modifie_le", "-id"],
                name="panier_proprietaire_maj_idx",
            ),
        ]

    def __str__(self) -> str:
        return self.nom or f"Panier {self.pk}"


class LigneExemplaire(models.Model):
    """Exemplaire d'un panier, avec pointage et traçabilité."""

    panier = models.ForeignKey(
        Panier,
        on_delete=models.CASCADE,
        related_name="lignes_exemplaires",
        verbose_name="panier",
    )
    exemplaire = models.ForeignKey(
        "catalogue.Exemplaire",
        on_delete=models.CASCADE,
        related_name="lignes_panier",
        verbose_name="exemplaire",
    )
    ajoute_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="lignes_panier_ajoutees",
        verbose_name="ajouté par",
    )
    ajoute_le = models.DateTimeField("ajouté le", auto_now_add=True)
    pointe = models.BooleanField("pointé", default=False)
    pointe_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="lignes_panier_pointees",
        verbose_name="pointé par",
    )
    pointe_le = models.DateTimeField("pointé le", null=True, blank=True)

    class Meta:
        verbose_name = "ligne de panier d'exemplaire"
        verbose_name_plural = "lignes de panier d'exemplaires"
        ordering = ["-ajoute_le", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["panier", "exemplaire"],
                name="ligne_exemplaire_panier_unique",
            ),
        ]
        indexes = [
            models.Index(
                fields=["panier", "-ajoute_le", "-id"],
                name="ligne_panier_ajout_idx",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.panier} — {self.exemplaire}"

    def clean(self) -> None:
        super().clean()
        if (
            self.panier_id is not None
            and self.panier.type != TypePanier.EXEMPLAIRES
        ):
            raise ValidationError(
                {"panier": "Ce panier n'accepte pas de lignes d'exemplaires."}
            )

    def save(self, *args, **kwargs):
        self.clean()
        return super().save(*args, **kwargs)
