"""Administration des localisations de comptes (superusers uniquement)."""
from django.contrib.auth.models import Group
from django.test import Client, TestCase

from accounts.models import Compte
from catalogue.models import Site

URL = "/administration/localisations-comptes/"


class LocalisationsComptesAdminTest(TestCase):
    def setUp(self):
        self.site_a = Site.objects.create(
            legacy_idlocation=1, libelle="Médiathèque A"
        )
        self.site_b = Site.objects.create(
            legacy_idlocation=2, libelle="Médiathèque B"
        )
        self.root = Compte.objects.create_superuser(
            username="root", password="Secret123!"
        )
        self.root.force_password_change = False
        self.root.save(update_fields=["force_password_change"])

        self.agent_a = Compte.objects.create_user(
            username="alice",
            password="Secret123!",
            first_name="Alice",
            last_name="Martin",
            is_staff=True,
            site=self.site_a,
        )
        self.agent_a.force_password_change = False
        self.agent_a.save(update_fields=["force_password_change"])
        self.groupe = Group.objects.create(name="Notices")
        self.agent_a.groups.add(self.groupe)

        self.agent_b = Compte.objects.create_user(
            username="bob",
            password="Secret123!",
            is_active=False,
        )
        self.client = Client()
        self.client.force_login(self.root)

    def _champ(self, compte):
        return f"site_{compte.pk}"

    def _donnees(self, **changements):
        comptes = {"agent_a": self.agent_a, "agent_b": self.agent_b}
        donnees = {}
        for nom, compte in comptes.items():
            valeur = changements.get(nom, compte.site)
            donnees[self._champ(compte)] = (
                "" if valeur is None else str(valeur.pk)
            )
        return donnees

    def test_anonyme_redirige_vers_la_connexion(self):
        reponse = Client().get(URL)
        self.assertEqual(reponse.status_code, 302)
        self.assertIn("/comptes/connexion/", reponse["Location"])
        self.assertIn(f"next={URL}", reponse["Location"])

    def test_staff_non_superuser_refuse(self):
        client = Client()
        client.force_login(self.agent_a)
        reponse = client.get(URL)
        self.assertEqual(reponse.status_code, 403)
        reponse = client.post(URL, self._donnees(agent_a=self.site_b))
        self.assertEqual(reponse.status_code, 403)
        self.agent_a.refresh_from_db()
        self.assertEqual(self.agent_a.site, self.site_a)

    def test_liste_et_formulaire(self):
        reponse = self.client.get(URL)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Localisations des comptes")
        self.assertContains(reponse, "Comment fonctionne la localisation ?")
        self.assertContains(reponse, "Les comptes superadministrateurs ne figurent pas dans cette liste")
        self.assertContains(reponse, "Alice Martin")
        self.assertContains(reponse, "@alice")
        self.assertContains(reponse, "Groupes : Notices")
        self.assertContains(reponse, "@bob")
        self.assertContains(reponse, "Inactif")
        self.assertContains(reponse, "Aucun groupe")
        self.assertContains(reponse, "Toutes les localisations (aucune)")
        self.assertContains(reponse, "Médiathèque A")
        self.assertContains(reponse, "Médiathèque B")

        form = reponse.context["form"]
        self.assertNotIn(self._champ(self.root), form.fields)
        self.assertEqual(
            set(form.fields),
            {self._champ(self.agent_a), self._champ(self.agent_b)},
        )
        self.assertEqual(
            form[self._champ(self.agent_a)].value(), str(self.site_a.pk)
        )
        self.assertEqual(form[self._champ(self.agent_b)].value(), "")
        self.assertEqual(
            [ligne["compte"] for ligne in reponse.context["lignes"]],
            [self.agent_a, self.agent_b],
        )

    def test_mise_a_jour_et_marquage_manuel(self):
        mot_de_passe = self.agent_a.password
        reponse = self.client.post(
            URL,
            self._donnees(agent_a=self.site_b, agent_b=self.site_a),
            follow=True,
        )
        self.assertRedirects(reponse, URL)
        self.assertContains(
            reponse, "La localisation de 2 comptes a été mise à jour."
        )
        self.assertContains(reponse, "Localisation définie manuellement", count=2)
        self.agent_a.refresh_from_db()
        self.agent_b.refresh_from_db()
        self.assertEqual(self.agent_a.site, self.site_b)
        self.assertEqual(self.agent_b.site, self.site_a)
        self.assertTrue(self.agent_a.site_defini_manuellement)
        self.assertTrue(self.agent_b.site_defini_manuellement)
        self.assertEqual(list(self.agent_a.groups.all()), [self.groupe])
        self.assertEqual(self.agent_a.password, mot_de_passe)
        self.assertFalse(self.agent_a.force_password_change)
        self.root.refresh_from_db()
        self.assertIsNone(self.root.site)

        # Un nouvel envoi identique ne modifie plus rien.
        reponse = self.client.post(
            URL,
            self._donnees(agent_a=self.site_b, agent_b=self.site_a),
            follow=True,
        )
        self.assertContains(reponse, "Aucune localisation n’a été modifiée.")
        self.assertEqual(
            Compte.objects.get(pk=self.agent_a.pk).site, self.site_b
        )

    def test_effacer_localisation_marque_manuellement(self):
        reponse = self.client.post(
            URL,
            self._donnees(agent_a=None, agent_b=None),
            follow=True,
        )
        self.assertRedirects(reponse, URL)
        self.assertContains(
            reponse, "La localisation de 1 compte a été mise à jour."
        )
        self.agent_a.refresh_from_db()
        self.assertIsNone(self.agent_a.site)
        self.assertTrue(self.agent_a.site_defini_manuellement)
        self.agent_b.refresh_from_db()
        self.assertIsNone(self.agent_b.site)
        self.assertFalse(self.agent_b.site_defini_manuellement)

    def test_site_invalide_annule_tout(self):
        donnees = self._donnees(agent_a=self.site_b)
        donnees[self._champ(self.agent_b)] = "999999"
        reponse = self.client.post(URL, donnees)
        self.assertEqual(reponse.status_code, 200)
        form = reponse.context["form"]
        self.assertIn(self._champ(self.agent_b), form.errors)
        self.assertContains(
            reponse, "Choisissez une localisation dans la liste."
        )
        self.assertContains(
            reponse,
            "Certaines localisations n’ont pas été enregistrées.",
        )
        self.agent_a.refresh_from_db()
        self.agent_b.refresh_from_db()
        self.assertEqual(self.agent_a.site, self.site_a)
        self.assertFalse(self.agent_a.site_defini_manuellement)
        self.assertIsNone(self.agent_b.site)
        self.assertFalse(self.agent_b.site_defini_manuellement)

    def test_champs_superuser_et_absents_ignores(self):
        donnees = {
            self._champ(self.agent_a): str(self.site_b.pk),
            self._champ(self.root): str(self.site_b.pk),
        }
        reponse = self.client.post(URL, donnees, follow=True)
        self.assertRedirects(reponse, URL)
        self.agent_a.refresh_from_db()
        self.agent_b.refresh_from_db()
        self.root.refresh_from_db()
        self.assertEqual(self.agent_a.site, self.site_b)
        self.assertTrue(self.agent_a.site_defini_manuellement)
        self.assertIsNone(self.agent_b.site)
        self.assertFalse(self.agent_b.site_defini_manuellement)
        self.assertIsNone(self.root.site)

    def test_aucun_compte_agent(self):
        Compte.objects.filter(is_superuser=False).delete()
        reponse = self.client.get(URL)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Aucun compte agent à paramétrer")
        self.assertContains(reponse, 'href="/admin/accounts/compte/"')
        self.assertEqual(list(reponse.context["form"].fields), [])

    def test_lien_depuis_le_tableau_de_bord(self):
        reponse = self.client.get("/administration/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Localisations des comptes")

    def test_navigation_module_administration_actif(self):
        reponse = self.client.get(URL)
        navigation = reponse.context["navigation"]
        self.assertEqual(navigation["module_actif"], "administration")
        lien = next(
            lien
            for groupe in navigation["sidebar_groupes"]
            for lien in groupe["liens"]
            if lien["url"] == URL
        )
        self.assertTrue(lien["actif"])
