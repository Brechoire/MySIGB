"""Identité du réseau : réglages d'affichage propres à une installation.

Une installation sert un réseau de médiathèques. Ces valeurs remplacent le
nom du logiciel dans l'interface ; elles ne conditionnent aucune règle métier.
"""
from django.core.exceptions import ValidationError
from django.db import models


class IdentiteReseau(models.Model):
    """Ligne unique (pk=1) portant l'identité affichée du réseau."""

    nom = models.CharField("nom du réseau", max_length=120, default="MySIGB")
    accroche = models.CharField(
        "accroche",
        max_length=160,
        blank=True,
        default="Gestion de bibliothèque",
    )
    description = models.TextField(
        "description",
        max_length=600,
        blank=True,
        default=(
            "Système intégré de gestion de bibliothèque : catalogue, emprunts, "
            "adhérents et comptes agents réunis dans un même outil."
        ),
    )
    logo = models.ImageField(
        "logo",
        upload_to="identite/",
        blank=True,
        max_length=255,
        help_text="PNG, JPEG ou WebP, 2 Mo maximum.",
    )
    modifie_le = models.DateTimeField("modifié le", auto_now=True)

    class Meta:
        verbose_name = "identité du réseau"
        verbose_name_plural = "identité du réseau"

    def __str__(self) -> str:
        return self.nom

    def clean(self):
        self.nom = self.nom.strip()
        if not self.nom:
            raise ValidationError({"nom": "Le nom du réseau est obligatoire."})

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def charger(cls) -> "IdentiteReseau":
        return cls.objects.get_or_create(pk=1)[0]
