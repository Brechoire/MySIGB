"""Modèles du catalogue : miroirs des tables PMB, avec modification locale.

Chaque modèle conserve l'identifiant PMB d'origine (``legacy_*``) pour rendre
l'import idempotent et traçable. Notice et sa couverture peuvent être modifiées
localement via la page dédiée ; ``modifie_manuellement`` les protège alors des
réimports PMB. Les libellés et ``help_text`` citent la colonne source. Aucune
contrainte FK n'existe dans PMB (MyISAM) : les liens ci-dessous sont les
hypothèses documentées dans ``docs/sql/RELATIONS_SQL.md``.

Exclusions assumées (aucun usage de consultation) : colonnes ``index_*``
(caches de recherche PMB), ``map_*`` (cartographie) et ``opac_*``.
``notices.thumbnail_url`` alimente les champs de couverture : images ``data:``
extraites en fichiers locaux, URL externes conservées, URL PMB différées.
"""
from django.db import models


class Site(models.Model):
    """Site du réseau (PMB ``docs_location``)."""

    legacy_idlocation = models.PositiveSmallIntegerField("identifiant PMB", unique=True)
    libelle = models.CharField("libellé", max_length=255, blank=True, default="")
    visible_opac = models.BooleanField("visible OPAC", default=True)

    class Meta:
        verbose_name = "site"
        verbose_name_plural = "sites"
        ordering = ["libelle"]

    def __str__(self) -> str:
        return self.libelle or f"Site {self.legacy_idlocation}"


class Section(models.Model):
    """Section interne (PMB ``docs_section``)."""

    legacy_idsection = models.PositiveSmallIntegerField("identifiant PMB", unique=True)
    libelle = models.CharField("libellé", max_length=255, blank=True, default="")
    libelle_opac = models.CharField("libellé OPAC", max_length=255, blank=True, default="")

    class Meta:
        verbose_name = "section"
        verbose_name_plural = "sections"
        ordering = ["libelle"]

    def __str__(self) -> str:
        return self.libelle or f"Section {self.legacy_idsection}"


class StatutExemplaire(models.Model):
    """Statut d'exemplaire (PMB ``docs_statut``)."""

    legacy_idstatut = models.PositiveSmallIntegerField("identifiant PMB", unique=True)
    libelle = models.CharField("libellé", max_length=255, blank=True, default="")
    libelle_opac = models.CharField("libellé OPAC", max_length=255, blank=True, default="")
    pret_flag = models.SmallIntegerField("prêtable", default=1)
    transfert_flag = models.SmallIntegerField("transférable", default=1)
    allow_resa = models.BooleanField("réservation autorisée", default=False)

    class Meta:
        verbose_name = "statut d'exemplaire"
        verbose_name_plural = "statuts d'exemplaire"
        ordering = ["libelle"]

    def __str__(self) -> str:
        return self.libelle or f"Statut {self.legacy_idstatut}"


class TypeDocument(models.Model):
    """Type de document d'exemplaire (PMB ``docs_type``)."""

    legacy_idtyp_doc = models.PositiveSmallIntegerField("identifiant PMB", unique=True)
    libelle = models.CharField("libellé", max_length=255, blank=True, default="")
    duree_pret = models.SmallIntegerField("durée de prêt (jours)", default=31)
    duree_resa = models.PositiveSmallIntegerField("durée de réservation (jours)", default=15)
    tarif_pret = models.DecimalField("tarif de prêt", max_digits=16, decimal_places=2, default=0)
    codage_import = models.CharField("code d'import PMB", max_length=255, blank=True, default="")

    class Meta:
        verbose_name = "type de document"
        verbose_name_plural = "types de document"
        ordering = ["libelle"]

    def __str__(self) -> str:
        return self.libelle or f"Type {self.legacy_idtyp_doc}"


class CodeStat(models.Model):
    """Code statistique d'exemplaire (PMB ``docs_codestat``)."""

    legacy_idcode = models.PositiveSmallIntegerField("identifiant PMB", unique=True)
    libelle = models.CharField("libellé", max_length=255, blank=True, default="")

    class Meta:
        verbose_name = "code statistique"
        verbose_name_plural = "codes statistiques"
        ordering = ["libelle"]

    def __str__(self) -> str:
        return self.libelle or f"Code {self.legacy_idcode}"


class Editeur(models.Model):
    """Éditeur (PMB ``publishers``). Les adresses ne sont pas affichées."""

    legacy_ed_id = models.PositiveSmallIntegerField("identifiant PMB", unique=True)
    nom = models.CharField("nom", max_length=255, blank=True, default="")
    site_web = models.CharField("site web", max_length=255, blank=True, default="")
    commentaire = models.TextField("commentaire", blank=True, default="")

    class Meta:
        verbose_name = "éditeur"
        verbose_name_plural = "éditeurs"
        ordering = ["nom"]

    def __str__(self) -> str:
        return self.nom or f"Éditeur {self.legacy_ed_id}"


class Collection(models.Model):
    """Collection éditoriale (PMB ``collections``)."""

    legacy_collection_id = models.PositiveSmallIntegerField("identifiant PMB", unique=True)
    nom = models.CharField("nom", max_length=255, blank=True, default="")
    issn = models.CharField("ISSN", max_length=12, blank=True, default="")
    editeur = models.ForeignKey(
        Editeur, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="collections", verbose_name="éditeur",
        help_text="PMB collections.collection_parent : identifiant de l'éditeur.",
    )

    class Meta:
        verbose_name = "collection"
        verbose_name_plural = "collections"
        ordering = ["nom"]

    def __str__(self) -> str:
        return self.nom or f"Collection {self.legacy_collection_id}"


class SousCollection(models.Model):
    """Sous-collection éditoriale (PMB ``sub_collections``)."""

    legacy_sub_coll_id = models.PositiveSmallIntegerField("identifiant PMB", unique=True)
    nom = models.CharField("nom", max_length=255, blank=True, default="")
    issn = models.CharField("ISSN", max_length=12, blank=True, default="")
    parent = models.ForeignKey(
        Collection, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="sous_collections", verbose_name="collection",
    )

    class Meta:
        verbose_name = "sous-collection"
        verbose_name_plural = "sous-collections"
        ordering = ["nom"]

    def __str__(self) -> str:
        return self.nom or f"Sous-collection {self.legacy_sub_coll_id}"


class Serie(models.Model):
    """Série (PMB ``series``)."""

    legacy_serie_id = models.PositiveSmallIntegerField("identifiant PMB", unique=True)
    nom = models.CharField("nom", max_length=255, blank=True, default="")

    class Meta:
        verbose_name = "série"
        verbose_name_plural = "séries"
        ordering = ["nom"]

    def __str__(self) -> str:
        return self.nom or f"Série {self.legacy_serie_id}"


class Categorie(models.Model):
    """Catégorie matière du thésaurus (PMB ``categories``).

    PK réelle PMB : ``(num_noeud, langue)``. Un identifiant Django est ajouté
    pour les liaisons ; l'unicité métier est conservée par contrainte.
    """

    legacy_num_noeud = models.PositiveIntegerField("numéro de nœud PMB")
    legacy_num_thesaurus = models.PositiveSmallIntegerField("thésaurus PMB", default=1)
    langue = models.CharField("langue", max_length=5, default="fr_FR")
    libelle = models.TextField("libellé", blank=True, default="")

    class Meta:
        verbose_name = "catégorie"
        verbose_name_plural = "catégories"
        ordering = ["libelle"]
        constraints = [
            models.UniqueConstraint(
                fields=["legacy_num_noeud", "langue"], name="categorie_noeud_langue_unique"
            )
        ]

    def __str__(self) -> str:
        return self.libelle or f"Catégorie {self.legacy_num_noeud}"


class Auteur(models.Model):
    """Autorité auteur (PMB ``authors``)."""

    legacy_author_id = models.PositiveIntegerField("identifiant PMB", unique=True)
    type_auteur = models.CharField(
        "type PMB", max_length=2, blank=True, default="",
        help_text="Valeur brute PMB author_type (70, 71, 72) ; signification à confirmer.",
    )
    nom = models.CharField("nom", max_length=255, blank=True, default="")
    nom_rejete = models.CharField("forme rejetée", max_length=255, blank=True, default="")
    date = models.CharField("dates", max_length=255, blank=True, default="")
    see = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="renvois", verbose_name="autorité de renvoi",
    )
    web = models.CharField("site web", max_length=255, blank=True, default="")
    commentaire = models.TextField("commentaire", blank=True, default="")
    lieu = models.CharField("lieu", max_length=255, blank=True, default="")
    ville = models.CharField("ville", max_length=255, blank=True, default="")
    pays = models.CharField("pays", max_length=255, blank=True, default="")
    subdivision = models.CharField("subdivision", max_length=255, blank=True, default="")
    numero = models.CharField("numéro", max_length=50, blank=True, default="")
    isni = models.CharField("ISNI", max_length=255, blank=True, default="")

    class Meta:
        verbose_name = "auteur"
        verbose_name_plural = "auteurs"
        ordering = ["nom"]

    def __str__(self) -> str:
        return self.nom or f"Auteur {self.legacy_author_id}"


class Notice(models.Model):
    """Notice bibliographique (PMB ``notices``).

    ``typdoc`` est un code PMB à deux caractères (a, g, j...) distinct des
    identifiants de ``TypeDocument`` : il est conservé brut.
    """

    legacy_notice_id = models.PositiveIntegerField("identifiant PMB", unique=True)
    typdoc = models.CharField("code type PMB", max_length=2, blank=True, default="")
    titre = models.TextField("titre", blank=True, default="")
    titre_complement = models.TextField("complément de titre", blank=True, default="")
    titre_complement_2 = models.TextField("complément de titre 2", blank=True, default="")
    titre_complement_3 = models.TextField("complément de titre 3", blank=True, default="")
    serie = models.ForeignKey(
        Serie, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="notices", verbose_name="série",
        help_text="PMB notices.tparent_id : identifiant de la série.",
    )
    numero_volume = models.CharField("numéro de volume", max_length=100, blank=True, default="")
    editeur_1 = models.ForeignKey(
        Editeur, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="notices_editeur_1", verbose_name="éditeur 1",
    )
    editeur_2 = models.ForeignKey(
        Editeur, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="notices_editeur_2", verbose_name="éditeur 2",
    )
    collection = models.ForeignKey(
        Collection, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="notices", verbose_name="collection",
    )
    sous_collection = models.ForeignKey(
        SousCollection, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="notices", verbose_name="sous-collection",
    )
    annee = models.CharField("année", max_length=50, blank=True, default="")
    mention_collection = models.CharField("mention de collection", max_length=255, blank=True, default="")
    mention_edition = models.CharField("mention d'édition", max_length=255, blank=True, default="")
    code = models.CharField(
        "code (ISBN/ISSN)", max_length=50, blank=True, default="", db_index=True,
    )
    nb_pages = models.CharField("nombre de pages", max_length=255, blank=True, default="")
    illustration = models.CharField("illustration", max_length=255, blank=True, default="")
    dimensions = models.CharField("dimensions", max_length=255, blank=True, default="")
    accompagnement = models.CharField("accompagnement", max_length=255, blank=True, default="")
    notes_generales = models.TextField("notes générales", blank=True, default="")
    notes_contenu = models.TextField("notes de contenu", blank=True, default="")
    resume = models.TextField("résumé", blank=True, default="")
    lien = models.TextField("lien", blank=True, default="")
    format_electronique = models.CharField("format électronique", max_length=255, blank=True, default="")
    niveau_biblio = models.CharField("niveau bibliographique", max_length=1, blank=True, default="m")
    niveau_hierar = models.CharField("niveau hiérarchique", max_length=1, blank=True, default="0")
    statut = models.SmallIntegerField("statut PMB", default=1)
    commentaire_gestion = models.TextField("commentaire de gestion", blank=True, default="")
    prix = models.CharField("prix", max_length=255, blank=True, default="")
    date_parution = models.DateField("date de parution", null=True, blank=True)
    cree_le = models.DateTimeField("créée le", null=True, blank=True)
    modifie_le = models.DateTimeField("modifiée le", null=True, blank=True)
    signature = models.CharField("signature", max_length=255, blank=True, default="")
    langue_indexation = models.CharField("langue d'indexation", max_length=20, blank=True, default="")
    couverture = models.ImageField(
        "couverture",
        upload_to="catalogue/couvertures/",
        blank=True,
        null=True,
        default="",
        max_length=255,
        help_text=(
            "Image locale de la couverture, extraite du dump PMB ou copiée "
            "dans media/catalogue/couvertures/."
        ),
    )
    couverture_url = models.URLField(
        "URL de la couverture externe",
        max_length=1000,
        blank=True,
        null=True,
        default="",
        help_text=(
            "URL directe d'une image hébergée sur un site externe "
            "(Amazon, Decitre, etc.)."
        ),
    )
    modifie_manuellement = models.BooleanField(
        "modifiée manuellement",
        default=False,
        help_text=(
            "Vrai après une modification dans MySIGB : l'import PMB ne "
            "remplace plus cette notice."
        ),
    )
    categories = models.ManyToManyField(
        Categorie, through="NoticeCategorie", related_name="notices", blank=True,
        verbose_name="catégories",
    )

    class Meta:
        verbose_name = "notice"
        verbose_name_plural = "notices"
        ordering = ["titre"]
        indexes = [
            models.Index(fields=["typdoc"], name="notice_typdoc_idx"),
            models.Index(fields=["statut"], name="notice_statut_idx"),
            models.Index(fields=["date_parution"], name="notice_date_par_idx"),
            models.Index(
                fields=["titre", "legacy_notice_id"], name="notice_titre_id_idx"
            ),
            models.Index(
                fields=["titre", "legacy_notice_id"],
                condition=models.Q(niveau_biblio="s"),
                name="periodique_titre_id_idx",
            ),
        ]

    def __str__(self) -> str:
        return self.titre or f"Notice {self.legacy_notice_id}"


class Bulletin(models.Model):
    """Bulletin de périodique (PMB ``bulletins``)."""

    legacy_bulletin_id = models.PositiveIntegerField("identifiant PMB", unique=True)
    notice = models.ForeignKey(
        Notice, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="bulletins", verbose_name="notice du périodique",
    )
    notice_depouillement = models.ForeignKey(
        Notice, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="bulletins_depouilles", verbose_name="notice de dépouillement",
        help_text="PMB bulletins.num_notice ; distinct du périodique mère.",
    )
    numero = models.CharField("numéro", max_length=255, blank=True, default="")
    mention_date = models.CharField("mention de date", max_length=255, blank=True, default="")
    date = models.DateField("date", null=True, blank=True)
    titre = models.TextField("titre", blank=True, default="")
    code_barres = models.CharField(
        "code-barres", max_length=30, blank=True, null=True,
        help_text="PMB bulletins.bulletin_cb : pas de contrainte UNIQUE observée.",
    )

    class Meta:
        verbose_name = "bulletin"
        verbose_name_plural = "bulletins"
        ordering = ["-date"]
        indexes = [
            models.Index(
                fields=["notice", "-date", "-legacy_bulletin_id"],
                name="bulletin_notice_date_idx",
            ),
        ]

    def __str__(self) -> str:
        return self.titre or self.numero or f"Bulletin {self.legacy_bulletin_id}"


class Exemplaire(models.Model):
    """Exemplaire physique (PMB ``exemplaires``).

    Rattaché à une notice (cas courant) ou à un bulletin de périodique.
    """

    legacy_expl_id = models.PositiveIntegerField("identifiant PMB", unique=True)
    code_barres = models.CharField(
        "code-barres", max_length=255, blank=True, null=True, unique=True,
        help_text="PMB expl_cb, UNIQUE ; conservé en chaîne (zéros initiaux).",
    )
    notice = models.ForeignKey(
        Notice, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="exemplaires", verbose_name="notice",
    )
    bulletin = models.ForeignKey(
        Bulletin, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="exemplaires", verbose_name="bulletin",
    )
    type_document = models.ForeignKey(
        TypeDocument, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="exemplaires", verbose_name="type de document",
    )
    cote = models.CharField("cote", max_length=255, blank=True, default="")
    section = models.ForeignKey(
        Section, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="exemplaires", verbose_name="section",
    )
    statut = models.ForeignKey(
        StatutExemplaire, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="exemplaires", verbose_name="statut",
    )
    site = models.ForeignKey(
        Site, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="exemplaires", verbose_name="site",
    )
    code_stat = models.ForeignKey(
        CodeStat, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="exemplaires", verbose_name="code statistique",
    )
    date_depot = models.DateField("date de dépôt", null=True, blank=True)
    date_retour = models.DateField("date de retour", null=True, blank=True)
    note = models.TextField("note", blank=True, default="")
    prix = models.CharField("prix", max_length=255, blank=True, default="")
    commentaire = models.TextField("commentaire", blank=True, default="")
    nb_parts = models.PositiveIntegerField("nombre de parties", default=1)
    last_empr_legacy = models.PositiveIntegerField(
        "dernier emprunteur PMB", default=0,
        help_text="PMB expl_lastempr : simple trace, pas de FK avant l'app adhérents.",
    )
    dernier_pret = models.DateField("dernier prêt", null=True, blank=True)
    cree_le = models.DateTimeField("créé le", null=True, blank=True)
    modifie_le = models.DateTimeField("modifié le", null=True, blank=True)

    class Meta:
        verbose_name = "exemplaire"
        verbose_name_plural = "exemplaires"
        ordering = ["legacy_expl_id"]
        indexes = [
            models.Index(fields=["cote", "legacy_expl_id"], name="ex_cote_idx"),
            models.Index(fields=["statut", "code_barres"], name="ex_statut_cb_idx"),
            models.Index(fields=["section", "code_barres"], name="ex_section_cb_idx"),
            models.Index(fields=["site", "code_barres"], name="ex_site_cb_idx"),
            models.Index(
                fields=["type_document", "code_barres"], name="ex_type_cb_idx"
            ),
        ]

    def __str__(self) -> str:
        return self.code_barres or self.cote or f"Exemplaire {self.legacy_expl_id}"


class Responsabilite(models.Model):
    """Liaison notice ↔ auteur avec fonction et ordre (PMB ``responsability``)."""

    auteur = models.ForeignKey(
        Auteur, on_delete=models.CASCADE, related_name="responsabilites",
        verbose_name="auteur",
    )
    notice = models.ForeignKey(
        Notice, on_delete=models.CASCADE, related_name="responsabilites",
        verbose_name="notice",
    )
    fonction = models.CharField(
        "fonction", max_length=4, blank=True, default="",
        help_text="Code de fonction PMB (ex. 070 = auteur).",
    )
    type_lien = models.PositiveSmallIntegerField("type de lien PMB", default=0)
    ordre = models.PositiveSmallIntegerField("ordre", default=0)

    class Meta:
        verbose_name = "responsabilité"
        verbose_name_plural = "responsabilités"
        ordering = ["ordre", "pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["notice", "auteur", "fonction", "ordre"],
                name="responsabilite_metier_unique",
            )
        ]

    def __str__(self) -> str:
        return f"{self.auteur} ({self.fonction})"


class NoticeCategorie(models.Model):
    """Liaison notice ↔ catégorie (PMB ``notices_categories``)."""

    notice = models.ForeignKey(
        Notice, on_delete=models.CASCADE, related_name="notices_categories",
        verbose_name="notice",
    )
    categorie = models.ForeignKey(
        Categorie, on_delete=models.CASCADE, related_name="notices_categories",
        verbose_name="catégorie",
    )
    num_vedette = models.PositiveSmallIntegerField("numéro de vedette", default=0)
    ordre_vedette = models.PositiveSmallIntegerField("ordre de vedette", default=1)
    ordre_categorie = models.PositiveSmallIntegerField("ordre de catégorie", default=0)

    class Meta:
        verbose_name = "catégorie de notice"
        verbose_name_plural = "catégories de notice"
        ordering = ["ordre_vedette", "ordre_categorie", "pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["notice", "categorie", "num_vedette"],
                name="notice_categorie_metier_unique",
            )
        ]

    def __str__(self) -> str:
        return f"{self.notice} — {self.categorie}"
