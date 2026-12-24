"""Formulaire de création et de modification d'un groupe d'accès."""
from __future__ import annotations

from django import forms
from django.contrib.auth.models import Group, Permission
from django.core.exceptions import ValidationError
from django.db import transaction

from accounts.models import Compte

LONGUEUR_MAX_NOM = 150


def _valeurs_selectionnees(valeur) -> set[str]:
    """Normalise la valeur d'un champ à choix multiples en ensemble de chaînes."""
    if valeur is None:
        return set()
    if isinstance(valeur, (str, int)):
        return {str(valeur)}
    return {str(element) for element in valeur}


class GroupeAccesForm(forms.Form):
    """Nom, pages autorisées et membres d'un groupe.

    Les permissions de pages et les comptes membres sont validés contre des
    querysets strictement limités : une requête forgée ne peut ni accorder une
    permission Django hors catalogue, ni ajouter un superuser au groupe.
    """

    required_css_class = "required"

    nom = forms.CharField(
        label="Nom du groupe",
        max_length=LONGUEUR_MAX_NOM,
        strip=True,
        widget=forms.TextInput(attrs={"autocomplete": "off"}),
        help_text="Par exemple « Médiathèque », « Communication » ou « Notices ».",
    )
    permissions = forms.ModelMultipleChoiceField(
        label="Pages autorisées",
        queryset=Permission.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )
    permissions_transversales = forms.ModelMultipleChoiceField(
        label="Permissions transversales",
        queryset=Permission.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )
    membres = forms.ModelMultipleChoiceField(
        label="Membres du groupe",
        queryset=Compte.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )

    def __init__(
        self,
        *args,
        groupe=None,
        sections_pages=None,
        comptes=None,
        permissions_transversales=None,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        self.groupe = groupe
        self.sections_pages = list(sections_pages or [])
        self.comptes = list(comptes or [])
        self.permissions_transversales = list(
            permissions_transversales or []
        )

        permissions_autorisees = [
            page["permission"]
            for section in self.sections_pages
            for page in section["pages"]
        ]
        self.fields["permissions"].queryset = Permission.objects.filter(
            pk__in=[permission.pk for permission in permissions_autorisees]
        )
        self.fields["permissions_transversales"].queryset = (
            Permission.objects.filter(
                pk__in=[
                    entree["permission"].pk
                    for entree in self.permissions_transversales
                ]
            )
        )
        self.fields["membres"].queryset = Compte.objects.filter(
            pk__in=[compte.pk for compte in self.comptes]
        )

    def clean_nom(self):
        nom = self.cleaned_data["nom"].strip()
        if not nom:
            raise ValidationError("Le nom du groupe est obligatoire.")
        doublons = Group.objects.filter(name__iexact=nom)
        if self.groupe is not None:
            doublons = doublons.exclude(pk=self.groupe.pk)
        if doublons.exists():
            raise ValidationError("Un groupe porte déjà ce nom.")
        return nom

    def sections_pour_gabarit(self) -> list[dict]:
        """Sections de pages avec l'état coché courant."""
        selection = _valeurs_selectionnees(self["permissions"].value())
        return [
            {
                "groupe": section["groupe"],
                "pages": [
                    {
                        **entree,
                        "coche": str(entree["permission"].pk) in selection,
                    }
                    for entree in section["pages"]
                ],
            }
            for section in self.sections_pages
        ]

    def membres_pour_gabarit(self) -> list[dict]:
        """Comptes membres disponibles avec l'état coché courant."""
        selection = _valeurs_selectionnees(self["membres"].value())
        return [
            {"compte": compte, "coche": str(compte.pk) in selection}
            for compte in self.comptes
        ]

    def permissions_transversales_pour_gabarit(self) -> list[dict]:
        """Permissions transversales déclarées avec l'état coché courant."""
        selection = _valeurs_selectionnees(
            self["permissions_transversales"].value()
        )
        return [
            {
                **entree,
                "coche": str(entree["permission"].pk) in selection,
            }
            for entree in self.permissions_transversales
        ]

    def enregistrer(self) -> Group:
        """Crée ou met à jour le groupe sans toucher aux droits étrangers."""
        if not hasattr(self, "cleaned_data"):
            raise ValueError("Le formulaire doit être validé avant enregistrement.")

        nom = self.cleaned_data["nom"]
        permissions_choisies = list(self.cleaned_data["permissions"]) + list(
            self.cleaned_data["permissions_transversales"]
        )
        membres_choisis = list(self.cleaned_data["membres"])
        permissions_gerees_pks = set(
            self.fields["permissions"].queryset.values_list("pk", flat=True)
        ) | set(
            self.fields["permissions_transversales"].queryset.values_list(
                "pk", flat=True
            )
        )

        with transaction.atomic():
            if self.groupe is None:
                groupe = Group.objects.create(name=nom)
            else:
                groupe = self.groupe
                groupe.name = nom
                groupe.save(update_fields=["name"])

            # On ne remplace que les permissions gérées par le formulaire
            # (pages + permissions transversales déclarées) : d'éventuelles
            # permissions Django étrangères du groupe restent intactes.
            permissions_gerees = groupe.permissions.filter(
                pk__in=permissions_gerees_pks
            )
            pk_choisis = [permission.pk for permission in permissions_choisies]
            groupe.permissions.remove(
                *permissions_gerees.exclude(pk__in=pk_choisis)
            )
            groupe.permissions.add(*permissions_choisies)

            # Seules les appartenances des comptes non-superusers sont gérées.
            # Un superuser reste membre si un autre écran l'y a placé, mais
            # n'a de toute façon besoin d'aucun groupe.
            membres_non_superusers = groupe.user_set.filter(is_superuser=False)
            pk_membres = [compte.pk for compte in membres_choisis]
            groupe.user_set.remove(
                *membres_non_superusers.exclude(pk__in=pk_membres)
            )
            groupe.user_set.add(*membres_choisis)

        self.groupe = groupe
        return groupe
