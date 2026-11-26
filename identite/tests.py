"""Tests de l'identité du réseau."""
from django.core.exceptions import ValidationError
from django.test import Client, TestCase

from accounts.models import Compte
from identite.models import IdentiteReseau


def _superuser(username="root"):
    compte = Compte.objects.create_user(username=username, password="Motdepasse123!")
    compte.is_staff = True
    compte.is_superuser = True
    compte.force_password_change = False
    compte.save()
    client = Client()
    client.force_login(compte)
    return client


class IdentiteReseauModeleTest(TestCase):
    def test_charger_cree_les_valeurs_par_defaut(self):
        identite = IdentiteReseau.charger()
        self.assertEqual(identite.pk, 1)
        self.assertEqual(identite.nom, "MySIGB")
        self.assertEqual(identite.accroche, "Gestion de bibliothèque")
        self.assertIn("Système intégré", identite.description)
        self.assertFalse(identite.logo)

    def test_charger_est_idempotent(self):
        IdentiteReseau.charger()
        IdentiteReseau.charger()
        self.assertEqual(IdentiteReseau.objects.count(), 1)

    def test_save_force_la_cle_primaire_a_1(self):
        IdentiteReseau(pk=99, nom="Autre").save()
        self.assertEqual(IdentiteReseau.objects.count(), 1)
        self.assertEqual(IdentiteReseau.objects.get().pk, 1)

    def test_nom_vide_est_refuse(self):
        with self.assertRaises(ValidationError):
            IdentiteReseau(nom="   ").full_clean()

    def test_str_retourne_le_nom(self):
        self.assertEqual(str(IdentiteReseau(nom="Réseau")), "Réseau")


class IdentiteContexteTest(TestCase):
    def test_context_processor_expose_l_identite(self):
        identite = IdentiteReseau.charger()
        identite.nom = "Réseau Test"
        identite.description = "Description test"
        identite.save()
        reponse = Client().get("/comptes/connexion/")
        self.assertEqual(reponse.context["identite"].nom, "Réseau Test")
        self.assertContains(reponse, 'name="description"')
        self.assertContains(reponse, "Description test")

    def test_premier_rendu_cree_l_identite(self):
        IdentiteReseau.objects.all().delete()
        Client().get("/comptes/connexion/")
        self.assertTrue(IdentiteReseau.objects.filter(pk=1).exists())


class PersonnalisationAccesTest(TestCase):
    def test_superuser_accede_a_la_page(self):
        reponse = _superuser().get("/administration/personnalisation/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Personnalisation")

    def test_staff_non_superuser_recoit_403(self):
        compte = Compte.objects.create_user(username="chef")
        compte.is_staff = True
        compte.force_password_change = False
        compte.save()
        client = Client()
        client.force_login(compte)
        self.assertEqual(
            client.get("/administration/personnalisation/").status_code, 403
        )

    def test_anonyme_redirige_vers_connexion(self):
        self.assertRedirects(
            Client().get("/administration/personnalisation/"),
            "/comptes/connexion/?next=/administration/personnalisation/",
        )

    def test_post_valide_met_a_jour_l_identite(self):
        reponse = _superuser().post(
            "/administration/personnalisation/",
            {
                "nom": "Réseau Test",
                "accroche": "Accroche test",
                "description": "Description test",
            },
        )
        self.assertRedirects(reponse, "/administration/personnalisation/")
        identite = IdentiteReseau.charger()
        self.assertEqual(identite.nom, "Réseau Test")
        self.assertEqual(identite.accroche, "Accroche test")

    def test_nom_vide_est_refuse(self):
        reponse = _superuser().post(
            "/administration/personnalisation/", {"nom": "   "}
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(IdentiteReseau.charger().nom, "MySIGB")

    def test_nom_trop_long_est_refuse(self):
        reponse = _superuser().post(
            "/administration/personnalisation/", {"nom": "x" * 121}
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "120")

    def test_derniere_modification_est_affichee(self):
        reponse = _superuser().get("/administration/personnalisation/")
        self.assertContains(reponse, "Dernière modification")
