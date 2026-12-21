"""Modèles des adhérents : miroirs des tables PMB (lecture seule).

Reprise des lecteurs (PMB ``empr``) et de leurs référentiels. Chaque modèle
conserve l'identifiant PMB d'origine (``legacy_*``) pour rendre l'import
idempotent et traçable. Aucune contrainte FK n'existe dans PMB (MyISAM) : les
liens ci-dessous sont les hypothèses documentées dans ``docs/sql``.

Exclusions de sécurité (jamais importées) : ``empr_password``,
``empr_password_is_encrypted``, ``empr_digest``, ``cle_validation``,
``empr_pnb_password``, ``empr_pnb_password_hint``, ``mfa_secret_code``,
``mfa_favorite`` et ``empr_ldap``.

Les coordonnées (adresse, courriel, téléphones) sont des données personnelles :
elles ne sont affichées que sur la fiche, jamais dans la liste ni dans les
journaux d'import.
"""
from django.db import models


class CategorieAdherent(models.Model):
    """Catégorie d'adhérent (PMB ``empr_categ``)."""

    legacy_id_categ_empr = models.PositiveSmallIntegerField(
        "identifiant PMB", unique=True
    )
    libelle = models.CharField("libellé", max_length=255, blank=True, default="")
    duree_adhesion = models.PositiveIntegerField(
        "durée d'adhésion (jours)", null=True, blank=True
    )
    age_min = models.PositiveSmallIntegerField("âge minimum", default=0)
    age_max = models.PositiveSmallIntegerField("âge maximum", default=0)

    class Meta:
        verbose_name = "catégorie d'adhérent"
        verbose_name_plural = "catégories d'adhérent"
        ordering = ["libelle", "legacy_id_categ_empr"]

    def __str__(self) -> str:
        return self.libelle or f"Catégorie {self.legacy_id_categ_empr}"


class CodeStatAdherent(models.Model):
    """Code statistique adhérent (PMB ``empr_codestat``)."""

    legacy_idcode = models.PositiveSmallIntegerField("identifiant PMB", unique=True)
    libelle = models.CharField("libellé", max_length=255, blank=True, default="")

    class Meta:
        verbose_name = "code statistique adhérent"
        verbose_name_plural = "codes statistiques adhérent"
        ordering = ["libelle", "legacy_idcode"]

    def __str__(self) -> str:
        return self.libelle or f"Code {self.legacy_idcode}"


class StatutAdherent(models.Model):
    """Statut d'adhérent (PMB ``empr_statut``)."""

    legacy_idstatut = models.PositiveSmallIntegerField("identifiant PMB", unique=True)
    libelle = models.CharField("libellé", max_length=255, blank=True, default="")
    allow_loan = models.BooleanField("prêt autorisé", default=True)

    class Meta:
        verbose_name = "statut d'adhérent"
        verbose_name_plural = "statuts d'adhérent"
        ordering = ["libelle", "legacy_idstatut"]

    def __str__(self) -> str:
        return self.libelle or f"Statut {self.legacy_idstatut}"


class GroupeAdherent(models.Model):
    """Groupe d'adhérents, familles et collectivités (PMB ``groupe``)."""

    legacy_id_groupe = models.PositiveIntegerField("identifiant PMB", unique=True)
    libelle = models.CharField("libellé", max_length=255)

    class Meta:
        verbose_name = "groupe d'adhérents"
        verbose_name_plural = "groupes d'adhérents"
        ordering = ["libelle", "legacy_id_groupe"]

    def __str__(self) -> str:
        return self.libelle or f"Groupe {self.legacy_id_groupe}"


class Adherent(models.Model):
    """Fiche lecteur (PMB ``empr``), sans aucun secret d'authentification."""

    legacy_empr_id = models.PositiveIntegerField("identifiant PMB", unique=True)
    code_barres = models.CharField(
        "code-barres",
        max_length=255,
        blank=True,
        null=True,
        help_text="PMB empr.empr_cb : pas de contrainte UNIQUE observée.",
    )
    nom = models.CharField("nom", max_length=255, blank=True, default="")
    prenom = models.CharField("prénom", max_length=255, blank=True, default="")

    adresse1 = models.CharField("adresse", max_length=255, blank=True, default="")
    adresse2 = models.CharField(
        "complément d'adresse", max_length=255, blank=True, default=""
    )
    code_postal = models.CharField(
        "code postal", max_length=10, blank=True, default=""
    )
    ville = models.CharField("ville", max_length=255, blank=True, default="")
    pays = models.CharField("pays", max_length=255, blank=True, default="")
    mail = models.CharField("courriel", max_length=255, blank=True, default="")
    tel1 = models.CharField("téléphone 1", max_length=255, blank=True, default="")
    tel2 = models.CharField("téléphone 2", max_length=255, blank=True, default="")
    profession = models.CharField("profession", max_length=255, blank=True, default="")
    ancien_numero = models.CharField("ancien numéro de lecteur", max_length=255, blank=True)
    date_naissance = models.DateField("date de naissance", null=True, blank=True)
    lieu_naissance = models.CharField("lieu de naissance", max_length=255, blank=True)
    departement_naissance = models.CharField("département de naissance", max_length=255, blank=True)
    sms_actif = models.BooleanField("SMS actif", null=True, blank=True)
    mailing_animations = models.BooleanField("mailing animations et informations", null=True, blank=True)
    portage_domicile = models.BooleanField("portage à domicile", null=True, blank=True)
    identifiant_opac = models.CharField("identifiant OPAC", max_length=255, db_index=True, default="")
    annee_naissance = models.PositiveSmallIntegerField(
        "année de naissance", null=True, blank=True
    )
    sexe = models.PositiveSmallIntegerField(
        "sexe (code PMB)", default=0, help_text="PMB empr.empr_sexe, code brut."
    )

    categorie = models.ForeignKey(
        CategorieAdherent,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="adherents",
        verbose_name="catégorie",
    )
    code_stat = models.ForeignKey(
        CodeStatAdherent,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="adherents",
        verbose_name="code statistique",
    )
    statut = models.ForeignKey(
        StatutAdherent,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="adherents",
        verbose_name="statut",
    )
    site = models.ForeignKey(
        "catalogue.Site",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="adherents",
        verbose_name="site",
        help_text="PMB empr.empr_location (docs_location.idlocation).",
    )

    date_adhesion = models.DateField("date d'adhésion", null=True, blank=True)
    date_expiration = models.DateField("date d'expiration", null=True, blank=True)
    date_fin_blocage = models.DateField("fin de blocage", null=True, blank=True)
    date_creation = models.DateTimeField("créé le", null=True, blank=True)
    date_modification = models.DateField("modifié le", null=True, blank=True)
    dernier_pret = models.DateField("dernier prêt", null=True, blank=True)
    total_prets = models.PositiveIntegerField("total des prêts", default=0)
    message = models.TextField("message", blank=True, default="")
    langue = models.CharField("langue", max_length=10, blank=True, default="fr")

    groupes = models.ManyToManyField(
        GroupeAdherent,
        through="AdhesionGroupe",
        related_name="adherents",
        blank=True,
        verbose_name="groupes",
    )

    class Meta:
        verbose_name = "adhérent"
        verbose_name_plural = "adhérents"
        ordering = ["nom", "prenom", "legacy_empr_id"]
        indexes = [
            models.Index(
                fields=["nom", "prenom", "legacy_empr_id"],
                name="adherents_nom_prenom_idx",
            ),
            models.Index(fields=["code_barres"], name="adherents_cb_idx"),
            models.Index(fields=["categorie", "nom"], name="adherents_categorie_idx"),
            models.Index(
                fields=["site", "nom", "prenom", "legacy_empr_id"],
                name="adherents_site_tri_idx",
            ),
            models.Index(
                fields=["date_adhesion", "nom", "prenom", "legacy_empr_id"],
                name="adherents_adhesion_tri_idx",
            ),
            models.Index(
                fields=["date_expiration", "nom", "prenom", "legacy_empr_id"],
                name="adherents_expiration_tri_idx",
            ),
            models.Index(fields=["statut", "nom"], name="adherents_statut_idx"),
        ]

    def __str__(self) -> str:
        nom_complet = f"{self.prenom} {self.nom}".strip()
        return nom_complet or self.code_barres or f"Adhérent {self.legacy_empr_id}"

    @property
    def nom_complet(self) -> str:
        return f"{self.prenom} {self.nom}".strip() or str(self)


class AccesOpac(models.Model):
    """Accès local indépendant des comptes agents et des mises à jour PMB."""

    adherent = models.OneToOneField(Adherent, on_delete=models.CASCADE, related_name="opac")
    mot_de_passe = models.CharField(max_length=128, editable=False, default="")
    empreinte = models.CharField(max_length=64, unique=True, null=True, editable=False)
    expiration = models.DateTimeField(null=True, editable=False)


class AdhesionGroupe(models.Model):
    """Liaison adhérent ↔ groupe (PMB ``empr_groupe``)."""

    adherent = models.ForeignKey(
        Adherent,
        on_delete=models.CASCADE,
        related_name="adhesions_groupes",
        verbose_name="adhérent",
    )
    groupe = models.ForeignKey(
        GroupeAdherent,
        on_delete=models.CASCADE,
        related_name="adhesions_groupes",
        verbose_name="groupe",
    )

    class Meta:
        verbose_name = "appartenance à un groupe"
        verbose_name_plural = "appartenances aux groupes"
        constraints = [
            models.UniqueConstraint(
                fields=["adherent", "groupe"], name="adhesion_groupe_unique"
            )
        ]

    def __str__(self) -> str:
        return f"{self.adherent} — {self.groupe}"
