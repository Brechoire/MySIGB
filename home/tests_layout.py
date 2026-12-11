"""Garde-fou du shell pleine largeur des pages authentifiées."""

from django.test import Client, TestCase

from accounts.models import Compte


class LayoutPleineLargeurTest(TestCase):
    def setUp(self):
        compte = Compte.objects.create_user(username="lecteur")
        compte.force_password_change = False
        compte.save()
        self.client = Client()
        self.client.force_login(compte)

    def test_shell_sans_plafond_de_largeur(self):
        reponse = self.client.get("/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(
            reponse,
            '<div class="flex w-full gap-6 px-4 py-6 sm:px-6 lg:px-8">',
        )
        self.assertNotContains(reponse, "max-w-[96rem]")

    def test_sidebar_et_colonne_de_contenu_conservees(self):
        reponse = self.client.get("/")
        self.assertContains(
            reponse,
            '<aside class="hidden w-64 shrink-0 lg:block">',
        )
        self.assertContains(reponse, '<div class="min-w-0 flex-1">')
