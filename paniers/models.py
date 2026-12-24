"""Paniers privés d'exemplaires.

Les clés locales (``id``) sont distinctes des identifiants PMB, portés par les
modèles du catalogue. Chaque type de panier possède sa propre table de lignes
reliée à une vraie clé étrangère ; la concordance du type est vérifiée à
chaque écriture d'une ligne. La provenance PMB des paniers sera prise en
charge séparément lors de la reprise des paniers (lot 4).
"""
from django.conf import settings
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class TypePanier(models.TextChoices):
    """Types de paniers livrés. Seul le type exemplaires existe en phase 1."""

    EXEMPLAIRES = "exemplaires", "Exemplaires"


class SourcePanierPMB(models.TextChoices):
    """Table PMB d'origine d'un panier repris."""

    CADDIE = "caddie", "Caddie PMB (catalogue)"


class MotifProprietairePMB(models.TextChoices):
    """Résultat du rapprochement automatique du propriétaire importé."""

    PROPOSE = "propose", "Correspondance unique"
    VIDE = "vide", "Libellé vide"
    AMBIGU = "ambigu", "Correspondance ambiguë"
    INACTIF = "inactif", "Compte inactif"
    INTROUVABLE = "introuvable", "Aucune correspondance"


class RolePanier(models.TextChoices):
    """Niveaux d'accès cumulatifs d'un partage de panier."""

    LECTEUR = "lecteur", "Lecteur"
    CONTRIBUTEUR = "contributeur", "Contributeur"
    GESTIONNAIRE = "gestionnaire", "Gestionnaire"
    PROPRIETAIRE = "proprietaire", "Propriétaire"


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
        permissions = [
            (
                "modifier_exemplaires_intersites",
                "Modifier les exemplaires de tous les sites",
            ),
        ]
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

    @property
    def role_effectif_libelle(self) -> str:
        role = getattr(self, "role_effectif", None)
        if not role:
            return ""
        try:
            return RolePanier(role).label
        except ValueError:
            return str(role)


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


class PanierPMBEnAttente(models.Model):
    """Panier d'exemplaires PMB importé en attente de validation.

    Les lignes sont conservées en JSON tant que le superadministrateur n'a pas
    choisi le propriétaire et les partages ; la validation crée le ``Panier``
    local et sa provenance dans une même transaction.
    """

    source = models.CharField(
        "source",
        max_length=30,
        choices=SourcePanierPMB.choices,
        default=SourcePanierPMB.CADDIE,
    )
    legacy_id = models.PositiveIntegerField("identifiant source")
    type_pmb = models.CharField("type PMB", max_length=20, default="EXPL")
    nom = models.CharField("nom", max_length=255)
    commentaire = models.TextField("commentaire", blank=True, default="")
    lignes = models.JSONField("lignes", default=list)
    nb_lignes = models.PositiveIntegerField("nombre de lignes", default=0)
    nb_pointes = models.PositiveIntegerField("nombre de lignes pointées", default=0)
    references_manquantes = models.PositiveIntegerField(
        "références manquantes", default=0
    )
    complet = models.BooleanField("complet", default=False)
    proprietaire_propose = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="paniers_pmb_proposes",
        verbose_name="propriétaire proposé",
    )
    motif_proprietaire = models.CharField(
        "motif du propriétaire",
        max_length=20,
        choices=MotifProprietairePMB.choices,
        default=MotifProprietairePMB.VIDE,
    )
    comptes_proposes = models.JSONField("comptes proposés", default=list)
    cree_le = models.DateTimeField("créé le", auto_now_add=True)
    modifie_le = models.DateTimeField("modifié le", auto_now=True)

    class Meta:
        verbose_name = "panier PMB en attente"
        verbose_name_plural = "paniers PMB en attente"
        ordering = ["source", "legacy_id"]
        constraints = [
            models.UniqueConstraint(
                fields=["source", "legacy_id"],
                name="panier_pmb_attente_source_unique",
            ),
            models.CheckConstraint(
                condition=Q(source__in=SourcePanierPMB.values),
                name="panier_pmb_attente_source_livre",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.nom} ({self.source} #{self.legacy_id})"

    @property
    def nb_non_pointes(self) -> int:
        return max(self.nb_lignes - self.nb_pointes, 0)


class ProvenancePanier(models.Model):
    """Provenance unique d'un panier importé, conservée après suppression."""

    source = models.CharField(
        "source",
        max_length=30,
        choices=SourcePanierPMB.choices,
        default=SourcePanierPMB.CADDIE,
    )
    legacy_id = models.PositiveIntegerField("identifiant source")
    panier = models.OneToOneField(
        Panier,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="provenance_pmb",
        verbose_name="panier",
    )
    importe_le = models.DateTimeField("importé le", auto_now_add=True)

    class Meta:
        verbose_name = "provenance de panier"
        verbose_name_plural = "provenances de paniers"
        ordering = ["source", "legacy_id"]
        constraints = [
            models.UniqueConstraint(
                fields=["source", "legacy_id"],
                name="provenance_panier_source_unique",
            ),
            models.CheckConstraint(
                condition=Q(source__in=SourcePanierPMB.values),
                name="provenance_panier_source_livre",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.source} #{self.legacy_id}"


class PartagePanier(models.Model):
    """Partage d'un panier avec un compte, un groupe ou un site.

    Chaque ligne vise exactement un destinataire. Le rôle effectif d'un compte
    est le plus élevé parmi ses partages applicables ; ce calcul est fait à
    chaque requête par les services.
    """

    panier = models.ForeignKey(
        Panier,
        on_delete=models.CASCADE,
        related_name="partages",
        verbose_name="panier",
    )
    role = models.CharField(
        "rôle",
        max_length=20,
        choices=RolePanier.choices,
        default=RolePanier.LECTEUR,
    )
    compte = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="partages_paniers",
        verbose_name="compte",
    )
    groupe = models.ForeignKey(
        Group,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="partages_paniers",
        verbose_name="groupe",
    )
    site = models.ForeignKey(
        "catalogue.Site",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="partages_paniers",
        verbose_name="site",
    )

    class Meta:
        verbose_name = "partage de panier"
        verbose_name_plural = "partages de paniers"
        ordering = ["pk"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    (
                        Q(compte__isnull=False)
                        & Q(groupe__isnull=True)
                        & Q(site__isnull=True)
                    )
                    | (
                        Q(compte__isnull=True)
                        & Q(groupe__isnull=False)
                        & Q(site__isnull=True)
                    )
                    | (
                        Q(compte__isnull=True)
                        & Q(groupe__isnull=True)
                        & Q(site__isnull=False)
                    )
                ),
                name="partage_panier_cible_unique",
            ),
            models.CheckConstraint(
                condition=Q(role__in=RolePanier.values),
                name="partage_panier_role_livre",
            ),
            models.UniqueConstraint(
                fields=["panier", "compte"],
                condition=Q(compte__isnull=False),
                name="partage_panier_compte_unique",
            ),
            models.UniqueConstraint(
                fields=["panier", "groupe"],
                condition=Q(groupe__isnull=False),
                name="partage_panier_groupe_unique",
            ),
            models.UniqueConstraint(
                fields=["panier", "site"],
                condition=Q(site__isnull=False),
                name="partage_panier_site_unique",
            ),
        ]

    def __str__(self) -> str:
        return (
            f"{self.panier} — {self.type_cible_libelle} "
            f"{self.libelle_cible} ({self.get_role_display()})"
        )

    def clean(self) -> None:
        super().clean()
        cibles = (self.compte_id, self.groupe_id, self.site_id)
        if sum(cible is not None for cible in cibles) != 1:
            raise ValidationError(
                "Un partage doit viser exactement un compte, un groupe ou un site."
            )

    def save(self, *args, **kwargs):
        self.clean()
        return super().save(*args, **kwargs)

    @property
    def type_cible(self) -> str:
        if self.compte_id is not None:
            return "compte"
        if self.groupe_id is not None:
            return "groupe"
        if self.site_id is not None:
            return "site"
        return ""

    @property
    def type_cible_libelle(self) -> str:
        return {
            "compte": "Compte",
            "groupe": "Groupe",
            "site": "Site",
        }.get(self.type_cible, "")

    @property
    def libelle_cible(self) -> str:
        if self.compte_id is not None:
            nom = self.compte.get_full_name().strip()
            if nom:
                return f"{nom} (@{self.compte.username})"
            return f"@{self.compte.username}"
        if self.groupe_id is not None:
            return self.groupe.name
        if self.site_id is not None:
            return self.site.libelle
        return ""
