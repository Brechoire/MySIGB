"""Formulaires de comptes."""
from django import forms
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm
from django.db import transaction


class ConnexionForm(AuthenticationForm):
    """Formulaire de connexion avec les champs obligatoires signalés."""

    required_css_class = "required"


class MotDePasseChangeForm(PasswordChangeForm):
    """Changement de mot de passe qui refuse de réutiliser l'ancien.

    Le changement forcé après import ou réinitialisation admin n'a de sens
    que si le nouveau secret est réellement différent de celui que
    l'administrateur connaît déjà.
    """

    required_css_class = "required"

    def clean(self):
        donnees = super().clean()
        ancien = donnees.get("old_password")
        nouveau = donnees.get("new_password1")
        if ancien and nouveau and ancien == nouveau:
            self.add_error(
                "new_password1",
                "Le nouveau mot de passe doit être différent de l'ancien.",
            )
        return donnees


class LocalisationsComptesForm(forms.Form):
    """Localisation de rattachement de chaque compte agent.

    Les champs sont construits pour les seuls comptes non-superusers fournis
    par la vue ; une requête forgée ne peut ni modifier un superuser ni
    choisir un site hors de la liste autorisée.
    """

    def __init__(self, *args, comptes, sites, **kwargs):
        super().__init__(*args, **kwargs)
        self.comptes = list(comptes)
        self.sites = list(sites)
        self._sites_par_pk = {str(site.pk): site for site in self.sites}
        choix = [("", "Toutes les localisations (aucune)")] + [
            (str(site.pk), site.libelle or f"Site {site.pk}")
            for site in self.sites
        ]
        for compte in self.comptes:
            self.fields[f"site_{compte.pk}"] = forms.ChoiceField(
                label="Localisation",
                choices=choix,
                required=False,
                initial=(
                    str(compte.site_id)
                    if compte.site_id is not None
                    else ""
                ),
                error_messages={
                    "invalid_choice": "Choisissez une localisation dans la liste."
                },
            )

    def lignes_pour_gabarit(self) -> list[dict]:
        """Lignes prêtes à afficher, dans l'ordre des comptes fournis."""
        lignes = []
        for compte in self.comptes:
            nom_affiche = compte.get_full_name().strip() or compte.username
            lignes.append(
                {
                    "compte": compte,
                    "nom_affiche": nom_affiche,
                    "groupes": sorted(
                        groupe.name for groupe in compte.groups.all()
                    ),
                    "champ": self[f"site_{compte.pk}"],
                }
            )
        return lignes

    def enregistrer(self) -> int:
        """Enregistre les seules localisations modifiées, en une transaction.

        Un compte dont la localisation change est marqué comme défini
        manuellement afin que l'import PMB ne la remplace plus.
        """
        if not hasattr(self, "cleaned_data"):
            raise ValueError("Le formulaire doit être validé avant enregistrement.")
        modifies = 0
        with transaction.atomic():
            for compte in self.comptes:
                nom_champ = f"site_{compte.pk}"
                # Un champ absent d'une requête forgée ne vide pas le compte.
                if nom_champ not in self.data:
                    continue
                valeur = self.cleaned_data[nom_champ]
                nouveau_site = self._sites_par_pk.get(valeur) if valeur else None
                nouveau_id = nouveau_site.pk if nouveau_site else None
                if nouveau_id == compte.site_id:
                    continue
                compte.site = nouveau_site
                compte.site_defini_manuellement = True
                compte.save(
                    update_fields=["site", "site_defini_manuellement"]
                )
                modifies += 1
        return modifies
