"""Formulaires des paniers d'exemplaires et de leurs partages."""
from django import forms
from django.contrib.auth.models import Group

from accounts.models import Compte
from catalogue.models import Site

from .import_pmb import roles_partages_valides, valider_attente_pmb
from .models import Panier, PartagePanier, RolePanier
from .services import (
    ajouter_partage,
    paniers_ajoutables,
    paniers_contenant_exemplaire,
)


class PanierForm(forms.ModelForm):
    """Création ou modification du nom et du commentaire d'un panier."""

    required_css_class = "required"

    class Meta:
        model = Panier
        fields = ("nom", "commentaire")
        labels = {
            "nom": "Nom du panier",
            "commentaire": "Commentaire",
        }
        help_texts = {
            "nom": "Un nom court pour reconnaître le panier.",
            "commentaire": "Facultatif : précisez l'usage prévu ou le contexte.",
        }
        widgets = {
            "nom": forms.TextInput(attrs={"autocomplete": "off"}),
            "commentaire": forms.Textarea(attrs={"rows": 4}),
        }


class PanierChoiceField(forms.ModelChoiceField):
    """Choix d'un panier lisible même lorsqu'il appartient à un autre compte."""

    compte = None

    def label_from_instance(self, obj):
        if self.compte is None or obj.proprietaire_id == self.compte.pk:
            return obj.nom
        proprietaire = (
            obj.proprietaire.get_full_name().strip()
            or obj.proprietaire.username
        )
        role = getattr(obj, "role_effectif_libelle", "")
        suffixe = f" · {role}" if role else ""
        return f"{obj.nom} — partagé par {proprietaire}{suffixe}"


class AjouterExemplaireForm(forms.Form):
    """Choix d'un panier compatible pour ajouter un exemplaire."""

    required_css_class = "required"
    panier = PanierChoiceField(
        queryset=Panier.objects.none(),
        label="Choisir un panier",
        widget=forms.RadioSelect,
        error_messages={
            "required": "Choisissez un panier de destination.",
            "invalid_choice": "Choisissez un panier de destination.",
        },
    )

    def __init__(self, *args, compte, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["panier"].compte = compte
        self.fields["panier"].queryset = paniers_ajoutables(compte).order_by(
            "-modifie_le", "-pk"
        )


class PartagePanierForm(forms.Form):
    """Ajout d'un partage vers un seul compte, groupe ou site."""

    required_css_class = "required"
    destinataire = forms.ChoiceField(
        label="Destinataire",
        required=True,
        widget=forms.Select(
            attrs={
                "autocomplete": "off",
                "aria-describedby": "destinataire-aide",
            }
        ),
        error_messages={
            "required": "Choisissez un destinataire.",
            "invalid_choice": (
                "Choisissez un destinataire valide et pas déjà partagé."
            ),
        },
    )
    role = forms.ChoiceField(
        label="Rôle",
        choices=RolePanier.choices,
        initial=RolePanier.LECTEUR,
        widget=forms.Select(attrs={"aria-describedby": "role-aide"}),
        error_messages={"invalid_choice": "Choisissez un rôle valide."},
    )

    def __init__(self, *args, panier, **kwargs):
        super().__init__(*args, **kwargs)
        self.panier = panier
        self._destinataires: dict[str, tuple[str, object]] = {}

        partages_existants = PartagePanier.objects.filter(panier=panier)
        comptes_exclus = set(
            partages_existants.filter(compte__isnull=False).values_list(
                "compte_id", flat=True
            )
        )
        groupes_exclus = set(
            partages_existants.filter(groupe__isnull=False).values_list(
                "groupe_id", flat=True
            )
        )
        sites_exclus = set(
            partages_existants.filter(site__isnull=False).values_list(
                "site_id", flat=True
            )
        )

        comptes = (
            Compte.objects.filter(is_active=True)
            .exclude(pk=panier.proprietaire_id)
            .exclude(pk__in=comptes_exclus)
            .only("pk", "username", "first_name", "last_name")
            .order_by("username")
        )
        groupes = (
            Group.objects.exclude(pk__in=groupes_exclus)
            .only("pk", "name")
            .order_by("name")
        )
        sites = (
            Site.objects.exclude(pk__in=sites_exclus)
            .only("pk", "libelle")
            .order_by("libelle")
        )

        choix: list[tuple[str, str | list[tuple[str, str]]]] = [
            ("", "Choisir un destinataire")
        ]

        choix_comptes = []
        for compte in comptes:
            cle = f"compte:{compte.pk}"
            nom = compte.get_full_name().strip()
            libelle = (
                f"{nom} (@{compte.username})" if nom else f"@{compte.username}"
            )
            choix_comptes.append((cle, libelle))
            self._destinataires[cle] = ("compte", compte)
        if choix_comptes:
            choix.append(("Comptes", choix_comptes))

        choix_groupes = []
        for groupe in groupes:
            cle = f"groupe:{groupe.pk}"
            choix_groupes.append((cle, groupe.name))
            self._destinataires[cle] = ("groupe", groupe)
        if choix_groupes:
            choix.append(("Groupes", choix_groupes))

        choix_sites = []
        for site in sites:
            cle = f"site:{site.pk}"
            choix_sites.append((cle, site.libelle))
            self._destinataires[cle] = ("site", site)
        if choix_sites:
            choix.append(("Sites", choix_sites))

        self.fields["destinataire"].choices = choix

    def enregistrer(self) -> PartagePanier:
        """Crée le partage validé via le service dédié."""
        if not hasattr(self, "cleaned_data"):
            raise ValueError("Le formulaire doit être validé avant enregistrement.")
        valeur = self.cleaned_data["destinataire"]
        type_cible, cible = self._destinataires[valeur]
        return ajouter_partage(
            self.panier,
            self.cleaned_data["role"],
            **{type_cible: cible},
        )


class ModifierPartageForm(forms.ModelForm):
    """Modification du rôle d'un partage existant."""

    required_css_class = "required"

    class Meta:
        model = PartagePanier
        fields = ("role",)
        labels = {"role": "Rôle de ce partage"}
        widgets = {"role": forms.Select}
        error_messages = {
            "role": {
                "required": "Choisissez un rôle.",
                "invalid_choice": "Choisissez un rôle valide.",
            }
        }


class ScanCodeBarresForm(forms.Form):
    """Saisie d'un code-barres scanné ou tapé au clavier."""

    required_css_class = "required"
    code_barres = forms.CharField(
        label="Code-barres",
        max_length=255,
        strip=True,
        error_messages={"required": "Saisissez un code-barres."},
        widget=forms.TextInput(
            attrs={
                "autocomplete": "off",
                "autocapitalize": "off",
                "spellcheck": "false",
            }
        ),
    )

    def __init__(self, *args, autofocus: bool = False, **kwargs):
        super().__init__(*args, **kwargs)
        if autofocus:
            self.fields["code_barres"].widget.attrs["autofocus"] = True


class PointerExemplaireForm(forms.Form):
    """Choix d'un panier contenant déjà l'exemplaire à pointer."""

    required_css_class = "required"
    panier = PanierChoiceField(
        queryset=Panier.objects.none(),
        label="Choisir un panier",
        widget=forms.RadioSelect,
        error_messages={
            "required": "Choisissez un panier de destination.",
            "invalid_choice": "Choisissez un panier de destination.",
        },
    )

    def __init__(self, *args, compte, exemplaire, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["panier"].compte = compte
        self.fields["panier"].queryset = (
            paniers_contenant_exemplaire(compte, exemplaire)
            .order_by("-modifie_le", "-pk")
        )


class ValidationPanierPMBForm(forms.Form):
    """Correction du propriétaire et des rôles avant validation d'un panier PMB."""

    required_css_class = "required"
    proprietaire = forms.ModelChoiceField(
        queryset=Compte.objects.none(),
        label="Propriétaire du panier",
        empty_label="Choisir un propriétaire",
        error_messages={
            "required": "Choisissez un propriétaire.",
            "invalid_choice": "Choisissez un compte propriétaire actif.",
        },
    )

    def __init__(self, *args, attente, **kwargs):
        super().__init__(*args, **kwargs)
        self.attente = attente
        self.fields["proprietaire"].queryset = (
            Compte.objects.filter(
                is_active=True,
                is_superuser=False,
            )
            .only("pk", "username", "first_name", "last_name")
            .order_by("username")
        )
        if attente.proprietaire_propose_id:
            self.fields["proprietaire"].initial = attente.proprietaire_propose_id

        self.comptes_proposes = [
            entree["compte"] for entree in roles_partages_valides(attente)
        ]
        for compte in self.comptes_proposes:
            self.fields[f"role_{compte.pk}"] = forms.ChoiceField(
                label=(
                    f"{compte.get_full_name().strip() or compte.username} "
                    f"(@{compte.username})"
                ),
                choices=[("", "Aucun partage")] + list(RolePanier.choices),
                initial=RolePanier.CONTRIBUTEUR.value,
                required=False,
            )

    def champs_partages_pour_gabarit(self) -> list[dict]:
        return [
            {
                "compte": compte,
                "champ": self[f"role_{compte.pk}"],
            }
            for compte in self.comptes_proposes
        ]

    def roles_par_compte(self) -> dict[int, str]:
        roles: dict[int, str] = {}
        for compte in self.comptes_proposes:
            valeur = self.cleaned_data.get(f"role_{compte.pk}")
            if valeur:
                roles[compte.pk] = valeur
        return roles

    def enregistrer(self):
        return valider_attente_pmb(
            self.attente,
            self.cleaned_data["proprietaire"],
            self.roles_par_compte(),
        )


class DeplacerSelectionForm(forms.Form):
    """Choix du panier compatible où déplacer la sélection."""

    required_css_class = "required"
    destination = PanierChoiceField(
        queryset=Panier.objects.none(),
        label="Panier de destination",
        empty_label="Choisir un panier",
        widget=forms.Select,
        error_messages={
            "required": "Choisissez un panier de destination.",
            "invalid_choice": "Choisissez un panier compatible accessible.",
        },
    )

    def __init__(self, *args, compte, panier, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["destination"].compte = compte
        self.fields["destination"].queryset = (
            paniers_ajoutables(compte)
            .exclude(pk=panier.pk)
            .filter(type=panier.type)
            .order_by("-modifie_le", "-pk")
        )
