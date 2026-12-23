"""Formulaire de recherche avancée du catalogue."""
from __future__ import annotations

from urllib.parse import urlsplit

from django import forms
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import UploadedFile
from django.db import transaction
from django.utils import timezone

from .couvertures import ErreurCouverture, convertir_couverture_webp
from .models import Notice
from .recherche_avancee import (
    bornes_date_souple,
    facettes_notices,
    options_exemplaires,
)

CHAMPS_TEXTE = (
    "q",
    "titre",
    "auteur",
    "categorie",
    "editeur",
    "collection",
    "sous_collection",
    "serie",
    "code",
    "identifiant",
    "code_barres",
    "cote",
)
CHAMPS_NOTICE = ("q", "titre", "auteur", "categorie", "code", "identifiant")
CHAMPS_DATE = ("date_debut", "date_fin")
CHAMPS_EDITEUR = ("editeur", "collection", "sous_collection", "serie")
CHAMPS_EXEMPLAIRE = (
    "code_barres",
    "cote",
    "site",
    "section",
    "statut_exemplaire",
    "type_exemplaire",
)

LIBELLES_CRITERES = {
    "q": "Tous les champs",
    "titre": "Titre",
    "auteur": "Auteur",
    "categorie": "Catégorie",
    "editeur": "Éditeur",
    "collection": "Collection",
    "sous_collection": "Sous-collection",
    "serie": "Série",
    "code": "ISBN / ISSN / numéro commercial",
    "identifiant": "Identifiant de la notice",
    "code_barres": "Code-barres d’exemplaire",
    "cote": "Cote",
    "site": "Site",
    "section": "Section",
    "statut_exemplaire": "Statut d’exemplaire",
    "type_exemplaire": "Type de document d’exemplaire",
    "type_notice": "Types de document",
    "statut_notice": "Statut de notice",
    "date": "Date de publication",
}


class RecherchePeriodiquesForm(forms.Form):
    titre = forms.CharField(
        label="Titre", required=False, max_length=255,
        help_text="Mots dans l’ordre de votre choix, avec ou sans accents.",
    )
    issn = forms.CharField(
        label="ISSN", required=False, max_length=50,
        help_text="Complet ou partiel, avec ou sans tiret.",
        widget=forms.TextInput(attrs={"placeholder": "Ex. 1234-567X"}),
    )


class RechercheAvanceeForm(forms.Form):
    """Valide les critères de la recherche avancée sans effet de bord."""

    q = forms.CharField(
        label="Tous les champs",
        required=False,
        max_length=100,
        widget=forms.TextInput(
            attrs={
                "id": "q",
                "type": "search",
                "placeholder": "Titre, auteur, catégorie, ISBN…",
                "aria-describedby": "recherche-aide",
                "autocomplete": "off",
            }
        ),
    )
    titre = forms.CharField(
        label="Titre",
        required=False,
        max_length=100,
        widget=forms.TextInput(attrs={"placeholder": "Titre ou complément de titre"}),
    )
    auteur = forms.CharField(
        label="Auteur",
        required=False,
        max_length=100,
        widget=forms.TextInput(attrs={"placeholder": "Nom ou prénom"}),
    )
    categorie = forms.CharField(
        label="Catégorie",
        required=False,
        max_length=100,
        widget=forms.TextInput(attrs={"placeholder": "Libellé de catégorie"}),
    )
    code = forms.CharField(
        label="ISBN / ISSN / numéro commercial",
        required=False,
        max_length=50,
        widget=forms.TextInput(attrs={"placeholder": "978-2-…"}),
    )
    identifiant = forms.CharField(
        label="Identifiant de la notice",
        required=False,
        max_length=20,
        widget=forms.TextInput(attrs={"inputmode": "numeric"}),
    )
    editeur = forms.CharField(
        label="Éditeur",
        required=False,
        max_length=100,
        widget=forms.TextInput(attrs={"placeholder": "Nom de l’éditeur"}),
    )
    collection = forms.CharField(
        label="Collection",
        required=False,
        max_length=100,
        widget=forms.TextInput(attrs={"placeholder": "Nom de la collection"}),
    )
    sous_collection = forms.CharField(
        label="Sous-collection",
        required=False,
        max_length=100,
        widget=forms.TextInput(attrs={"placeholder": "Nom de la sous-collection"}),
    )
    serie = forms.CharField(
        label="Série",
        required=False,
        max_length=100,
        widget=forms.TextInput(attrs={"placeholder": "Nom de la série"}),
    )
    code_barres = forms.CharField(
        label="Code-barres d’exemplaire",
        required=False,
        max_length=60,
        widget=forms.TextInput(attrs={"placeholder": "Code-barres"}),
    )
    cote = forms.CharField(
        label="Cote",
        required=False,
        max_length=100,
        widget=forms.TextInput(attrs={"placeholder": "Cote"}),
    )
    type_notice = forms.MultipleChoiceField(required=False)
    statut_notice = forms.MultipleChoiceField(required=False)
    date_mode = forms.ChoiceField(
        label="Mode de date",
        required=False,
        initial="exacte",
        choices=(("exacte", "Date exacte"), ("periode", "Période")),
    )
    date_debut = forms.CharField(
        label="Date de début",
        required=False,
        max_length=10,
        widget=forms.TextInput(attrs={"placeholder": "AAAA, MM/AAAA ou JJ/MM/AAAA"}),
    )
    date_fin = forms.CharField(
        label="Date de fin",
        required=False,
        max_length=10,
        widget=forms.TextInput(attrs={"placeholder": "AAAA, MM/AAAA ou JJ/MM/AAAA"}),
    )
    site = forms.ChoiceField(label="Site", required=False)
    section = forms.ChoiceField(label="Section", required=False)
    statut_exemplaire = forms.ChoiceField(
        label="Statut d’exemplaire", required=False
    )
    type_exemplaire = forms.ChoiceField(
        label="Type de document d’exemplaire", required=False
    )

    def __init__(self, *args, facettes=None, options=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.facettes = facettes if facettes is not None else facettes_notices()
        self.options = options if options is not None else options_exemplaires()
        self.fields["type_notice"].choices = [
            (facette.valeur, f"{facette.libelle} ({facette.nombre})")
            for facette in self.facettes["types"]
        ]
        self.fields["statut_notice"].choices = [
            (facette.valeur, f"{facette.libelle} ({facette.nombre})")
            for facette in self.facettes["statuts"]
        ]
        for nom in ("site", "section", "statut_exemplaire", "type_exemplaire"):
            self.fields[nom].choices = self.options[nom]
        self.date_min = None
        self.date_max = None

    def clean_identifiant(self):
        valeur = (self.cleaned_data.get("identifiant") or "").strip()
        if valeur and not valeur.isdigit():
            raise forms.ValidationError("Identifiant numérique attendu.")
        return valeur

    def clean(self):
        cleaned = super().clean()
        mode = cleaned.get("date_mode") or "exacte"
        debut_texte = (cleaned.get("date_debut") or "").strip()
        fin_texte = (cleaned.get("date_fin") or "").strip()
        self.date_min = None
        self.date_max = None
        if not debut_texte and not fin_texte:
            return cleaned
        if mode == "exacte":
            if not debut_texte:
                self.add_error(
                    "date_debut", "Saisissez la date exacte à rechercher."
                )
                return cleaned
            try:
                self.date_min, self.date_max = bornes_date_souple(debut_texte)
            except ValueError as exc:
                self.add_error("date_debut", str(exc))
            return cleaned
        if debut_texte:
            try:
                self.date_min, _fin = bornes_date_souple(debut_texte)
            except ValueError as exc:
                self.add_error("date_debut", str(exc))
        if fin_texte:
            try:
                _debut, self.date_max = bornes_date_souple(fin_texte)
            except ValueError as exc:
                self.add_error("date_fin", str(exc))
        if (
            self.date_min is not None
            and self.date_max is not None
            and self.date_min > self.date_max
        ):
            self.add_error(
                "date_fin",
                "La date de fin doit être postérieure ou égale à la date de début.",
            )
        return cleaned

    def a_des_criteres(self) -> bool:
        if not self.is_valid():
            return False
        donnees = self.cleaned_data
        return bool(
            any((donnees.get(nom) or "").strip() for nom in CHAMPS_TEXTE)
            or donnees.get("type_notice")
            or donnees.get("statut_notice")
            or self.date_min
            or self.date_max
            or any(
                donnees.get(nom)
                for nom in ("site", "section", "statut_exemplaire", "type_exemplaire")
            )
        )

    def a_des_criteres_avances(self) -> bool:
        if not self.is_valid():
            return False
        return self.a_des_criteres() and not self.est_recherche_simple()

    def est_recherche_simple(self) -> bool:
        if not self.is_valid():
            return False
        donnees = self.cleaned_data
        if not (donnees.get("q") or "").strip():
            return False
        return not bool(
            any((donnees.get(nom) or "").strip() for nom in CHAMPS_TEXTE if nom != "q")
            or donnees.get("type_notice")
            or donnees.get("statut_notice")
            or self.date_min
            or self.date_max
            or any(
                donnees.get(nom)
                for nom in ("site", "section", "statut_exemplaire", "type_exemplaire")
            )
        )

    def onglet_actif(self) -> str:
        if self.is_bound and not self.is_valid():
            champs_en_erreur = set(self.errors.keys())
            if champs_en_erreur & set(CHAMPS_EXEMPLAIRE):
                return "exemplaire"
            if champs_en_erreur & set(CHAMPS_EDITEUR):
                return "editeur"
            return "notice"
        if self.is_valid():
            donnees = self.cleaned_data
            if any(donnees.get(nom) for nom in CHAMPS_EXEMPLAIRE):
                return "exemplaire"
            if any(donnees.get(nom) for nom in CHAMPS_EDITEUR):
                return "editeur"
        return "notice"

    def criteres_actifs(self) -> list[dict]:
        """Retourne les critères saisis avec leurs paramètres d'URL à retirer."""
        if not self.is_valid():
            return []
        donnees = self.cleaned_data
        criteres = []
        for nom in CHAMPS_TEXTE:
            valeur = (donnees.get(nom) or "").strip()
            if valeur:
                criteres.append(
                    {
                        "nom": nom,
                        "libelle": LIBELLES_CRITERES[nom],
                        "valeur": valeur,
                        "parametres": (nom,),
                    }
                )
        if donnees.get("type_notice"):
            libelles = {
                facette.valeur: facette.libelle for facette in self.facettes["types"]
            }
            criteres.append(
                {
                    "nom": "type_notice",
                    "libelle": LIBELLES_CRITERES["type_notice"],
                    "valeur": ", ".join(
                        libelles.get(valeur, valeur)
                        for valeur in donnees["type_notice"]
                    ),
                    "parametres": ("type_notice",),
                }
            )
        if donnees.get("statut_notice"):
            libelles = {
                facette.valeur: facette.libelle
                for facette in self.facettes["statuts"]
            }
            criteres.append(
                {
                    "nom": "statut_notice",
                    "libelle": LIBELLES_CRITERES["statut_notice"],
                    "valeur": ", ".join(
                        libelles.get(valeur, valeur)
                        for valeur in donnees["statut_notice"]
                    ),
                    "parametres": ("statut_notice",),
                }
            )
        if self.date_min or self.date_max:
            if self.date_min == self.date_max:
                texte_date = self.date_min.strftime("%d/%m/%Y")
            elif self.date_min and self.date_max:
                texte_date = (
                    f"du {self.date_min.strftime('%d/%m/%Y')} "
                    f"au {self.date_max.strftime('%d/%m/%Y')}"
                )
            elif self.date_min:
                texte_date = f"à partir du {self.date_min.strftime('%d/%m/%Y')}"
            else:
                texte_date = f"jusqu’au {self.date_max.strftime('%d/%m/%Y')}"
            criteres.append(
                {
                    "nom": "date",
                    "libelle": LIBELLES_CRITERES["date"],
                    "valeur": texte_date,
                    "parametres": ("date_mode", "date_debut", "date_fin"),
                }
            )
        for nom in ("site", "section", "statut_exemplaire", "type_exemplaire"):
            valeur = donnees.get(nom)
            if valeur:
                libelles = dict(self.options[nom])
                criteres.append(
                    {
                        "nom": nom,
                        "libelle": LIBELLES_CRITERES[nom],
                        "valeur": libelles.get(str(valeur), str(valeur)),
                        "parametres": (nom,),
                    }
                )
        return criteres


CHAMPS_MODIFIABLES_NOTICE = (
    "titre",
    "titre_complement",
    "titre_complement_2",
    "titre_complement_3",
    "typdoc",
    "serie",
    "numero_volume",
    "editeur_1",
    "editeur_2",
    "collection",
    "sous_collection",
    "annee",
    "mention_collection",
    "mention_edition",
    "code",
    "prix",
    "date_parution",
    "langue_indexation",
    "nb_pages",
    "illustration",
    "dimensions",
    "accompagnement",
    "format_electronique",
    "resume",
    "notes_generales",
    "notes_contenu",
    "lien",
    "niveau_biblio",
    "niveau_hierar",
    "statut",
    "commentaire_gestion",
    "signature",
    "couverture_url",
)


class ModifierNoticeForm(forms.ModelForm):
    """Modification locale des champs éditables d'une notice."""

    required_css_class = "required"

    couverture_fichier = forms.FileField(
        label="Nouveau fichier de couverture",
        required=False,
        widget=forms.FileInput(
            attrs={
                "accept": "image/*",
                "aria-describedby": "couverture-fichier-aide",
            }
        ),
        help_text=(
            "PNG, JPEG, WebP, GIF et autres images : le fichier est converti "
            "automatiquement en WebP optimisé (10 Mo maximum)."
        ),
    )
    supprimer_couverture = forms.BooleanField(
        label="Supprimer la couverture actuelle",
        required=False,
        initial=False,
        help_text="Retire l'URL et/ou le fichier de couverture actuel.",
    )

    class Meta:
        model = Notice
        fields = CHAMPS_MODIFIABLES_NOTICE
        labels = {
            "titre": "Titre",
            "titre_complement": "Complément de titre",
            "titre_complement_2": "Complément de titre 2",
            "titre_complement_3": "Complément de titre 3",
            "typdoc": "Code type PMB",
            "numero_volume": "Numéro de volume",
            "mention_collection": "Mention de collection",
            "mention_edition": "Mention d'édition",
            "code": "ISBN / ISSN",
            "prix": "Prix",
            "date_parution": "Date de parution",
            "langue_indexation": "Langue d'indexation",
            "nb_pages": "Nombre de pages",
            "illustration": "Illustration",
            "dimensions": "Dimensions",
            "accompagnement": "Accompagnement",
            "format_electronique": "Format électronique",
            "resume": "Résumé",
            "notes_generales": "Notes générales",
            "notes_contenu": "Notes de contenu",
            "lien": "Lien",
            "niveau_biblio": "Niveau bibliographique",
            "niveau_hierar": "Niveau hiérarchique",
            "statut": "Statut PMB",
            "commentaire_gestion": "Commentaire de gestion",
            "signature": "Signature",
            "couverture_url": "URL de la couverture",
        }
        help_texts = {
            "typdoc": "Code PMB à deux caractères (a, g, j…), distinct du type d'exemplaire.",
            "serie": "Série PMB d'origine (notices.tparent_id).",
            "niveau_biblio": "Code PMB à un caractère (m par défaut).",
            "niveau_hierar": "Code PMB à un caractère (0 par défaut).",
            "statut": "Statut PMB brut de la notice.",
            "langue_indexation": "Code langue court, par exemple fr.",
            "lien": "URL ou lien externe associé à la notice.",
            "couverture_url": (
                "URL directe d'une image externe (http:// ou https://). "
                "Elle est remplacée si vous envoyez un fichier."
            ),
        }
        widgets = {
            "titre": forms.TextInput(attrs={"maxlength": 500}),
            "titre_complement": forms.TextInput(),
            "titre_complement_2": forms.TextInput(),
            "titre_complement_3": forms.TextInput(),
            "typdoc": forms.TextInput(attrs={"maxlength": 2}),
            "annee": forms.TextInput(attrs={"maxlength": 50}),
            "code": forms.TextInput(attrs={"maxlength": 50}),
            "date_parution": forms.DateInput(
                format="%Y-%m-%d", attrs={"type": "date"}
            ),
            "resume": forms.Textarea(attrs={"rows": 5}),
            "notes_generales": forms.Textarea(attrs={"rows": 4}),
            "notes_contenu": forms.Textarea(attrs={"rows": 4}),
            "commentaire_gestion": forms.Textarea(attrs={"rows": 3}),
            "lien": forms.Textarea(attrs={"rows": 2}),
            "couverture_url": forms.URLInput(
                attrs={"type": "url", "placeholder": "https://…"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._ancien_fichier = (
            self.instance.couverture.name if self.instance.couverture else ""
        )
        self._url_initiale = (self.instance.couverture_url or "").strip()
        self._couverture_convertie: tuple[str, object] | None = None
        for nom in (
            "serie",
            "editeur_1",
            "editeur_2",
            "collection",
            "sous_collection",
        ):
            if nom in self.fields:
                self.fields[nom].empty_label = "Non renseigné"
        self.fields["supprimer_couverture"].initial = False

    def clean_couverture_url(self):
        url = (self.cleaned_data.get("couverture_url") or "").strip()
        if not url:
            return ""
        analyse = urlsplit(url)
        if analyse.scheme.lower() not in ("http", "https") or not analyse.netloc:
            raise ValidationError(
                "L'URL de la couverture doit commencer par http:// ou https://."
            )
        return url

    def clean_couverture_fichier(self):
        fichier = self.cleaned_data.get("couverture_fichier")
        if not isinstance(fichier, UploadedFile):
            return None
        try:
            self._couverture_convertie = convertir_couverture_webp(
                fichier, self.instance.legacy_notice_id
            )
        except ErreurCouverture as exc:
            raise ValidationError(str(exc)) from exc
        return fichier

    def clean(self):
        donnees = super().clean()
        fichier = donnees.get("couverture_fichier")
        supprimer = donnees.get("supprimer_couverture")
        url = (donnees.get("couverture_url") or "").strip()
        if fichier and supprimer:
            self.add_error(
                "supprimer_couverture",
                "Impossible de supprimer et d'envoyer une nouvelle couverture "
                "en même temps.",
            )
        elif supprimer and url and url != self._url_initiale:
            self.add_error(
                "supprimer_couverture",
                "Choisissez soit une nouvelle URL, soit la suppression de la "
                "couverture.",
            )
        return donnees

    def save(self, commit=True):
        instance = super().save(commit=False)
        if not instance._state.adding and not self.has_changed():
            return instance

        stockage = instance._meta.get_field("couverture").storage
        ancien_fichier = self._ancien_fichier
        fichier = self.cleaned_data.get("couverture_fichier")
        supprimer = self.cleaned_data.get("supprimer_couverture")
        url = (self.cleaned_data.get("couverture_url") or "").strip()
        fichier_a_supprimer = ""
        if fichier and self._couverture_convertie is not None:
            nom, contenu = self._couverture_convertie
            if stockage.exists(nom):
                nom_enregistre = nom
            else:
                nom_enregistre = stockage.save(nom, contenu)
            instance.couverture.name = nom_enregistre
            instance.couverture_url = ""
            if ancien_fichier and ancien_fichier != nom_enregistre:
                fichier_a_supprimer = ancien_fichier
        elif supprimer:
            if ancien_fichier:
                fichier_a_supprimer = ancien_fichier
            instance.couverture = ""
            instance.couverture_url = ""
        elif url and url != self._url_initiale:
            if ancien_fichier:
                fichier_a_supprimer = ancien_fichier
            instance.couverture = ""
            instance.couverture_url = url
        else:
            instance.couverture_url = url

        instance.modifie_manuellement = True
        instance.modifie_le = timezone.now()
        if commit:
            with transaction.atomic():
                instance.save()
                if (
                    fichier_a_supprimer
                    and fichier_a_supprimer != instance.couverture.name
                    and fichier_a_supprimer.startswith("catalogue/couvertures/")
                ):
                    transaction.on_commit(
                        lambda nom=fichier_a_supprimer: stockage.delete(nom)
                    )
        return instance
