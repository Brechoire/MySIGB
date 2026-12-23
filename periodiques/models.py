"""Périodiques : abonnements et circulation des bulletins.

Les modèles s'inspirent des tables PMB ``abts_abts``, ``serialcirc``,
``serialcirc_diff``, ``serialcirc_expl`` et ``serialcirc_circ``. Les
identifiants source ``legacy_*`` sont conservés pour un import idempotent ;
les saisies natives les laissent vides.
"""
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class Abonnement(models.Model):
    """Abonnement à un périodique dans une localisation (PMB ``abts_abts``)."""

    legacy_abt_id = models.PositiveIntegerField(
        "identifiant PMB", unique=True, null=True, blank=True
    )
    nom = models.CharField("nom", max_length=255)
    periodique = models.ForeignKey(
        "catalogue.Notice",
        on_delete=models.PROTECT,
        related_name="abonnements_periodiques",
        verbose_name="périodique",
    )
    site = models.ForeignKey(
        "catalogue.Site",
        on_delete=models.PROTECT,
        related_name="abonnements_periodiques",
        verbose_name="localisation",
    )
    date_debut = models.DateField("date de début", null=True, blank=True)
    date_fin = models.DateField("date de fin", null=True, blank=True)
    actif = models.BooleanField("actif", default=True)

    class Meta:
        verbose_name = "abonnement"
        verbose_name_plural = "abonnements"
        ordering = ["nom", "pk"]

    def clean(self):
        if (
            self.date_debut
            and self.date_fin
            and self.date_fin < self.date_debut
        ):
            raise ValidationError(
                {"date_fin": "La date de fin doit suivre la date de début."}
            )

    def __str__(self) -> str:
        return self.nom or f"Abonnement {self.pk}"


class ListeCirculation(models.Model):
    """Paramétrage d'une circulation de bulletins (PMB ``serialcirc``)."""

    class TypeCirculation(models.TextChoices):
        ROTATIVE = "rotative", "Rotative"
        ETOILE = "etoile", "Étoile"

    legacy_serialcirc_id = models.PositiveIntegerField(
        "identifiant PMB", unique=True, null=True, blank=True
    )
    abonnement = models.ForeignKey(
        Abonnement,
        on_delete=models.CASCADE,
        related_name="listes_circulation",
        verbose_name="abonnement",
    )
    type_circulation = models.CharField(
        "type de circulation",
        max_length=10,
        choices=TypeCirculation.choices,
        default=TypeCirculation.ROTATIVE,
    )
    sans_retour = models.BooleanField("sans retour", default=False)
    pointage_obligatoire = models.BooleanField(
        "pointage obligatoire", default=False
    )
    duree_consultation = models.PositiveSmallIntegerField(
        "durée de consultation (jours)", default=0
    )

    class Meta:
        verbose_name = "liste de circulation"
        verbose_name_plural = "listes de circulation"
        ordering = ["abonnement__nom", "pk"]

    def __str__(self) -> str:
        suffixe = " — sans retour" if self.sans_retour else ""
        return (
            f"{self.abonnement.nom} — "
            f"{self.get_type_circulation_display()}{suffixe}"
        )


class DestinataireCirculation(models.Model):
    """Destinataire individuel d'une liste (PMB ``serialcirc_diff``)."""

    legacy_serialcirc_diff_id = models.PositiveIntegerField(
        "identifiant PMB", unique=True, null=True, blank=True
    )
    liste = models.ForeignKey(
        ListeCirculation,
        on_delete=models.CASCADE,
        related_name="destinataires",
        verbose_name="liste de circulation",
    )
    adherent = models.ForeignKey(
        "adherents.Adherent",
        on_delete=models.CASCADE,
        related_name="destinataires_circulation_periodique",
        verbose_name="adhérent",
    )
    ordre = models.PositiveSmallIntegerField("ordre", default=0)
    duree_consultation = models.PositiveSmallIntegerField(
        "durée de consultation (jours)", null=True, blank=True
    )

    class Meta:
        verbose_name = "destinataire de circulation"
        verbose_name_plural = "destinataires de circulation"
        ordering = ["ordre", "pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["liste", "ordre"],
                name="destinataire_circulation_ordre_unique",
            )
        ]

    def __str__(self) -> str:
        return f"{self.adherent} ({self.liste})"


class ExemplaireCirculation(models.Model):
    """Suivi actif d'un exemplaire de bulletin (PMB ``serialcirc_expl``)."""

    class Etat(models.TextChoices):
        A_FAIRE_CIRCULER = "a_faire_circuler", "À faire circuler"
        EN_CIRCULATION = "en_circulation", "En circulation"

    LIBELLES_CLASSEMENT = {
        "a_faire_circuler": "À faire circuler",
        "en_circulation": "En cours de circulation",
        "sans_retour": "Sans retour",
    }

    legacy_serialcirc_expl_id = models.PositiveIntegerField(
        "identifiant PMB", unique=True, null=True, blank=True
    )
    exemplaire = models.OneToOneField(
        "catalogue.Exemplaire",
        on_delete=models.CASCADE,
        related_name="circulation_periodique",
        verbose_name="exemplaire",
    )
    liste = models.ForeignKey(
        ListeCirculation,
        on_delete=models.CASCADE,
        related_name="exemplaires_en_circulation",
        verbose_name="liste de circulation",
    )
    etat = models.CharField(
        "état",
        max_length=20,
        choices=Etat.choices,
        default=Etat.A_FAIRE_CIRCULER,
    )
    date_bulletinage = models.DateTimeField(
        "date de bulletinage", null=True, blank=True
    )
    date_debut = models.DateField("date de début", null=True, blank=True)
    cree_le = models.DateTimeField("créé le", auto_now_add=True)
    modifie_le = models.DateTimeField("modifié le", auto_now=True)

    class Meta:
        verbose_name = "exemplaire en circulation"
        verbose_name_plural = "exemplaires en circulation"
        ordering = ["pk"]

    def clean(self):
        erreurs = {}
        if self.exemplaire_id:
            bulletin = self.exemplaire.bulletin
            if bulletin is None:
                erreurs["exemplaire"] = (
                    "L'exemplaire doit être rattaché à un bulletin de périodique."
                )
            elif (
                self.liste_id
                and bulletin.notice_id != self.liste.abonnement.periodique_id
            ):
                erreurs["exemplaire"] = (
                    "Le bulletin de l'exemplaire n'appartient pas au périodique "
                    "de cet abonnement."
                )
        if erreurs:
            raise ValidationError(erreurs)

    def __str__(self) -> str:
        code = self.exemplaire.code_barres if self.exemplaire_id else ""
        return f"{code or f'Exemplaire {self.exemplaire_id}'} ({self.liste})"

    @property
    def classement(self) -> str:
        if self.liste.sans_retour:
            return "sans_retour"
        if self.etat == self.Etat.A_FAIRE_CIRCULER:
            return "a_faire_circuler"
        return "en_circulation"

    @property
    def classement_libelle(self) -> str:
        return self.LIBELLES_CLASSEMENT[self.classement]

    @property
    def etape_courante(self):
        for etape in self.etapes.all():
            if etape.date_pointage is None:
                return etape
        return None

    @property
    def etape_courante_id(self):
        etape = self.etape_courante
        return etape.pk if etape else None

    @property
    def est_en_retard(self) -> bool:
        if self.classement != "en_circulation":
            return False
        etape = self.etape_courante
        return bool(
            etape
            and etape.date_prevue
            and etape.date_prevue < timezone.localdate()
        )

    @property
    def jours_retard(self) -> int:
        if not self.est_en_retard:
            return 0
        return (timezone.localdate() - self.etape_courante.date_prevue).days

    @property
    def destinataires_affiches(self):
        """Destinataire courant, ou liste ordonnée avant départ / sans retour."""
        if (
            self.classement == "sans_retour"
            or self.etat == self.Etat.A_FAIRE_CIRCULER
        ):
            return [
                destinataire.adherent
                for destinataire in self.liste.destinataires.all()
            ]
        etape = self.etape_courante
        if etape:
            return [etape.destinataire.adherent]
        return []


class EtapeCirculation(models.Model):
    """Étape ordonnée d'un exemplaire en circulation (PMB ``serialcirc_circ``)."""

    legacy_serialcirc_circ_id = models.PositiveIntegerField(
        "identifiant PMB", unique=True, null=True, blank=True
    )
    exemplaire_circulation = models.ForeignKey(
        ExemplaireCirculation,
        on_delete=models.CASCADE,
        related_name="etapes",
        verbose_name="exemplaire en circulation",
    )
    destinataire = models.ForeignKey(
        DestinataireCirculation,
        on_delete=models.PROTECT,
        related_name="etapes",
        verbose_name="destinataire",
    )
    ordre = models.PositiveSmallIntegerField("ordre", default=0)
    date_prevue = models.DateField("date prévue", null=True, blank=True)
    date_pointage = models.DateField("date de retour pointée", null=True, blank=True)

    class Meta:
        verbose_name = "étape de circulation"
        verbose_name_plural = "étapes de circulation"
        ordering = ["ordre", "pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["exemplaire_circulation", "ordre"],
                name="etape_circulation_ordre_unique",
            )
        ]

    def __str__(self) -> str:
        return (
            f"Étape {self.ordre} — {self.destinataire.adherent} "
            f"({self.exemplaire_circulation_id})"
        )

    @property
    def duree_effective(self) -> int:
        """Durée de consultation : celle du destinataire, sinon celle de la liste."""
        duree = self.destinataire.duree_consultation
        if duree is None:
            duree = self.destinataire.liste.duree_consultation
        return max(0, duree or 0)
