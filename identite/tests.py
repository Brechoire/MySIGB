"""Tests de l'identité du réseau."""
from django.core.exceptions import ValidationError
from django.test import Client, TestCase

from identite.models import IdentiteReseau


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
