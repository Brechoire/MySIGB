"""Navigation par modules : onglets du header et sidebar contextuelle."""
from django.test import Client, TestCase

from accounts.models import Compte


def _client(staff=False, username="lecteur", superuser=False):
    compte = Compte.objects.create_user(username=username)
    compte.force_password_change = False
    compte.is_staff = staff or superuser
    compte.is_superuser = superuser
    compte.save()
    client = Client()
    client.force_login(compte)
    return client


class NavigationModulesTest(TestCase):
    def test_accueil_sidebar_accueil(self):
        reponse = _client().get("/")
        self.assertEqual(reponse.status_code, 200)
        navigation = reponse.context["navigation"]
        self.assertEqual(navigation["module_actif"], "accueil")
        self.assertEqual(
            [module["label"] for module in navigation["modules"]],
            ["Accueil", "Catalogue", "Suivi"],
        )
        self.assertEqual(
            [groupe["titre"] for groupe in navigation["sidebar_groupes"]],
            ["Tableau de bord", "Accès rapides"],
        )
        labels = [
            lien["label"]
            for groupe in navigation["sidebar_groupes"]
            for lien in groupe["liens"]
        ]
        for attendu in (
            "Vue d'ensemble",
            "Structures enregistrées",
            "Fonctionnalités",
            "Suivi des travaux",
        ):
            self.assertIn(attendu, labels)
        self.assertNotIn("Administration", labels)
        self.assertContains(reponse, "<aside")

    def test_accueil_staff_voit_le_module_administration(self):
        reponse = _client(staff=True).get("/")
        navigation = reponse.context["navigation"]
        self.assertIn(
            "Administration",
            [module["label"] for module in navigation["modules"]],
        )
        labels = [
            lien["label"]
            for groupe in navigation["sidebar_groupes"]
            for lien in groupe["liens"]
        ]
        self.assertIn("Administration", labels)

    def test_connexion_sans_navigation(self):
        reponse = Client().get("/comptes/connexion/")
        self.assertEqual(reponse.context["navigation"]["modules"], [])
        self.assertNotContains(reponse, "<aside")
        self.assertNotContains(reponse, "Tableau de bord")

    def test_changement_mot_de_passe_sans_navigation(self):
        client = _client()
        reponse = client.get("/comptes/mot-de-passe/")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.context["navigation"]["modules"], [])
        self.assertNotContains(reponse, "<aside")

    def test_catalogue_module_actif_et_sidebar(self):
        reponse = _client().get("/catalogue/")
        navigation = reponse.context["navigation"]
        self.assertEqual(navigation["module_actif"], "catalogue")
        recherche = navigation["sidebar_groupes"][0]
        self.assertEqual(recherche["titre"], "Recherche")
        self.assertTrue(recherche["ouvert"])
        self.assertEqual(
            [lien["label"] for lien in recherche["liens"]],
            ["Notices", "Exemplaires"],
        )
        self.assertTrue(recherche["liens"][0]["actif"])
        self.assertFalse(recherche["liens"][1]["actif"])
        documents = next(
            groupe
            for groupe in navigation["sidebar_groupes"]
            if groupe["titre"] == "Documents"
        )
        nouvelle_notice = documents["liens"][0]
        self.assertTrue(nouvelle_notice["a_venir"])
        self.assertIsNone(nouvelle_notice["url"])
        self.assertContains(reponse, "Recherche")
        self.assertContains(reponse, "Menu Catalogue")

    def test_catalogue_exemplaires_active_le_bon_lien(self):
        reponse = _client().get("/catalogue/exemplaires/")
        recherche = reponse.context["navigation"]["sidebar_groupes"][0]
        self.assertFalse(recherche["liens"][0]["actif"])
        self.assertTrue(recherche["liens"][1]["actif"])

    def test_fiche_compte_reste_dans_le_module_accueil(self):
        Compte.objects.create_user(username="jdupont")
        reponse = _client(staff=True).get("/comptes/jdupont/")
        self.assertEqual(reponse.context["navigation"]["module_actif"], "accueil")

    def test_suivi_module_actif_et_sidebar(self):
        reponse = _client().get("/suivi/")
        navigation = reponse.context["navigation"]
        self.assertEqual(navigation["module_actif"], "suivi")
        travaux = navigation["sidebar_groupes"][0]
        self.assertEqual(travaux["titre"], "Travaux")
        self.assertTrue(travaux["ouvert"])
        self.assertEqual(
            [lien["label"] for lien in travaux["liens"]],
            ["Vue d'ensemble", "Dernier plan", "Historique"],
        )
        self.assertTrue(travaux["liens"][0]["actif"])


class AdministrationNavigationTest(TestCase):
    def test_page_administration_staff(self):
        reponse = _client(staff=True, username="chef").get("/administration/")
        self.assertEqual(reponse.status_code, 200)
        navigation = reponse.context["navigation"]
        self.assertEqual(navigation["module_actif"], "administration")
        gestion = navigation["sidebar_groupes"][0]
        self.assertEqual(gestion["titre"], "Gestion")
        self.assertEqual(
            [lien["label"] for lien in gestion["liens"]],
            ["Vue d'ensemble", "Comptes structures", "Groupes et permissions"],
        )
        self.assertTrue(gestion["liens"][0]["actif"])
        self.assertContains(reponse, "Administration")

    def test_page_administration_non_staff_redirige(self):
        reponse = _client().get("/administration/")
        self.assertEqual(reponse.status_code, 302)

    def test_superuser_voit_le_lien_personnalisation(self):
        reponse = _client(
            staff=True, username="root", superuser=True
        ).get("/administration/")
        navigation = reponse.context["navigation"]
        labels = [
            lien["label"]
            for groupe in navigation["sidebar_groupes"]
            for lien in groupe["liens"]
        ]
        self.assertIn("Personnalisation", labels)
        self.assertEqual(navigation["module_actif"], "administration")

    def test_staff_non_superuser_ne_voit_pas_personnalisation(self):
        reponse = _client(staff=True).get("/administration/")
        self.assertNotContains(reponse, "Personnalisation")

    def test_carte_personnalisation_visible_superuser(self):
        reponse = _client(
            staff=True, username="root", superuser=True
        ).get("/administration/")
        self.assertContains(reponse, 'href="/administration/personnalisation/"')

    def test_carte_personnalisation_masquee_staff(self):
        reponse = _client(staff=True).get("/administration/")
        self.assertNotContains(
            reponse, 'href="/administration/personnalisation/"'
        )
