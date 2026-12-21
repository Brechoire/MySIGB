"""Formulaire de recherche avancée du catalogue."""
from __future__ import annotations

from django import forms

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
