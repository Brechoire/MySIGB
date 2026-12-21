"""Modèles des prêts : miroirs PMB en lecture seule (encours et historique).

Reprise de ``pret`` (prêts en cours, clé PMB = exemplaire) et de
``pret_archive`` (historique). Les identifiants PMB d'origine sont conservés
en ``legacy_*`` pour rendre l'import idempotent et traçable.

Minimisation RGPD : les champs dénormalisés de l'historique (adresse, ville,
profession, catégorie, statut, sexe, groupe de l'emprunteur, localisations et
métadonnées de l'exemplaire) ne sont jamais importés. Seuls les identifiants
et dates utiles à la consultation sont conservés ; les liens vers les
adhérents, exemplaires, notices et bulletins sont rétablis par ces
identifiants.
"""
from django.db import models
from django.utils import timezone


class Pret(models.Model):
    """Prêt en cours (PMB ``pret``), un seul par exemplaire (clé PMB)."""

    legacy_idexpl = models.PositiveIntegerField(
        "identifiant PMB de l'exemplaire", unique=True
    )
    legacy_idempr = models.PositiveIntegerField(
        "identifiant PMB de l'adhérent", db_index=True
    )
    adherent = models.ForeignKey(
        "adherents.Adherent",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="prets_en_cours",
        verbose_name="adhérent",
    )
    exemplaire = models.OneToOneField(
        "catalogue.Exemplaire",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="pret_en_cours",
        verbose_name="exemplaire",
    )
    date_pret = models.DateTimeField("date du prêt", null=True, blank=True)
    date_retour_prevue = models.DateField(
        "retour prévu le", null=True, blank=True
    )
    date_retour_initiale = models.DateField(
        "retour initialement prévu le", null=True, blank=True
    )
    niveau_relance = models.PositiveSmallIntegerField(
        "niveau de relance", default=0
    )
    date_relance = models.DateField("dernière relance", null=True, blank=True)
    nb_prolongations = models.PositiveSmallIntegerField(
        "prolongations", default=0
    )
    pret_court = models.BooleanField("prêt court", default=False)
    pret_pnb = models.BooleanField("prêt PNB", default=False)

    class Meta:
        verbose_name = "prêt en cours"
        verbose_name_plural = "prêts en cours"
        ordering = ["date_retour_prevue", "legacy_idexpl"]
        indexes = [
            models.Index(
                fields=["date_retour_prevue"], name="prets_retour_prev_idx"
            ),
        ]

    def __str__(self) -> str:
        emprunteur = self.adherent or f"adhérent PMB {self.legacy_idempr}"
        exemplaire = self.exemplaire or f"exemplaire PMB {self.legacy_idexpl}"
        return f"{emprunteur} — {exemplaire}"

    @property
    def est_en_retard(self) -> bool:
        """Échéance dépassée ; une échéance inconnue n'est jamais un retard."""
        return (
            self.date_retour_prevue is not None
            and self.date_retour_prevue < timezone.localdate()
        )

    @property
    def jours_retard(self) -> int:
        if not self.est_en_retard:
            return 0
        return (timezone.localdate() - self.date_retour_prevue).days

    @property
    def notice_cible(self):
        exemplaire = self.exemplaire if self.exemplaire_id else None
        if exemplaire is None:
            return None
        if exemplaire.notice_id:
            return exemplaire.notice
        if exemplaire.bulletin_id and exemplaire.bulletin.notice_id:
            return exemplaire.bulletin.notice
        return None

    @property
    def bulletin_cible(self):
        if self.exemplaire_id and self.exemplaire.bulletin_id:
            return self.exemplaire.bulletin
        return None


class PretArchive(models.Model):
    """Prêt archivé (PMB ``pret_archive``), sans champ personnel dénormalisé."""

    legacy_arc_id = models.PositiveIntegerField("identifiant PMB", unique=True)
    date_debut = models.DateTimeField("début du prêt", null=True, blank=True)
    date_fin = models.DateTimeField("fin du prêt", null=True, blank=True)
    legacy_idempr = models.PositiveIntegerField(
        "identifiant PMB de l'adhérent", db_index=True
    )
    legacy_idexpl = models.PositiveIntegerField(
        "identifiant PMB de l'exemplaire", db_index=True
    )
    legacy_idnotice = models.PositiveIntegerField(
        "identifiant PMB de la notice", default=0
    )
    legacy_idbulletin = models.PositiveIntegerField(
        "identifiant PMB du bulletin", default=0
    )
    adherent = models.ForeignKey(
        "adherents.Adherent",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="prets_historique",
        verbose_name="adhérent",
    )
    exemplaire = models.ForeignKey(
        "catalogue.Exemplaire",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="prets_historique",
        verbose_name="exemplaire",
    )
    notice = models.ForeignKey(
        "catalogue.Notice",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="prets_historique",
        verbose_name="notice",
    )
    bulletin = models.ForeignKey(
        "catalogue.Bulletin",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="prets_historique",
        verbose_name="bulletin",
    )
    nb_prolongations = models.PositiveSmallIntegerField(
        "prolongations", default=0
    )

    class Meta:
        verbose_name = "prêt archivé"
        verbose_name_plural = "prêts archivés"
        ordering = ["-date_debut", "-legacy_arc_id"]
        indexes = [
            models.Index(
                fields=["adherent", "-date_debut"],
                name="pretarch_adherent_date_idx",
            ),
            models.Index(fields=["date_debut"], name="pretarch_debut_idx"),
            models.Index(fields=["date_fin"], name="pretarch_fin_idx"),
        ]

    def __str__(self) -> str:
        emprunteur = self.adherent or f"adhérent PMB {self.legacy_idempr}"
        return f"Prêt {self.legacy_arc_id} — {emprunteur}"

    @property
    def duree_jours(self) -> int | None:
        if self.date_debut is None or self.date_fin is None:
            return None
        return (self.date_fin.date() - self.date_debut.date()).days

    @property
    def notice_cible(self):
        if self.notice_id:
            return self.notice
        if self.bulletin_id and self.bulletin.notice_id:
            return self.bulletin.notice
        if self.exemplaire_id:
            exemplaire = self.exemplaire
            if exemplaire.notice_id:
                return exemplaire.notice
            if exemplaire.bulletin_id and exemplaire.bulletin.notice_id:
                return exemplaire.bulletin.notice
        return None

    @property
    def bulletin_cible(self):
        if self.bulletin_id:
            return self.bulletin
        if self.exemplaire_id and self.exemplaire.bulletin_id:
            return self.exemplaire.bulletin
        return None
