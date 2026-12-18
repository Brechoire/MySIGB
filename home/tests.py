import gzip

from django.db import connection
from django.template.loader import render_to_string
from django.test import Client, RequestFactory, TestCase
from django.test.utils import CaptureQueriesContext

from accounts.models import Compte


def _client_connecte(staff=False, superuser=False, username=None):
    if superuser:
        compte = Compte.objects.create_superuser(
            username=username or "root", password="Secret123!"
        )
    else:
        compte = Compte.objects.create_user(username=username or "lecteur")
    compte.force_password_change = False
    compte.is_staff = staff
    compte.is_superuser = superuser
    compte.save()
    client = Client()
    client.force_login(compte)
    return client


def _stats_vides():
    return {"total": 0, "actifs": 0, "staff": 0, "mot_de_passe_a_changer": 0}


class AccueilUtilisateursTest(TestCase):
    def test_accueil_liste_les_comptes_en_tableau_pour_le_superuser(self):
        Compte.objects.create_user(username="jdupont", first_name="Jeanne", last_name="Dupont")
        Compte.objects.create_user(username="pmb_api")
        reponse = _client_connecte(superuser=True).get("/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "jdupont")
        self.assertContains(reponse, "pmb_api")
        self.assertContains(reponse, "Jeanne")
        self.assertContains(reponse, "<table")
        self.assertContains(reponse, "Liste des structures enregistrées")

    def test_accueil_masque_lannuaire_aux_non_superusers(self):
        Compte.objects.create_user(username="jdupont", first_name="Jeanne", last_name="Dupont")
        for staff in (False, True):
            with self.subTest(staff=staff):
                reponse = _client_connecte(
                    staff=staff, username=f"lecteur-{staff}"
                ).get("/")
                self.assertEqual(reponse.status_code, 200)
                self.assertNotContains(reponse, "jdupont")
                self.assertNotContains(reponse, "Jeanne")
                self.assertNotContains(reponse, "<table")
                self.assertNotContains(reponse, "Jamais connecté")
                self.assertNotContains(reponse, "Mot de passe à changer")
                self.assertNotContains(reponse, 'href="/comptes/jdupont/"')
                self.assertContains(reponse, "réservé au superadministrateur")

    def test_accueil_affiche_les_initiales_au_superuser(self):
        Compte.objects.create_user(username="jdupont", first_name="Jeanne", last_name="Dupont")
        reponse = _client_connecte(superuser=True).get("/")
        self.assertContains(reponse, ">JD<")

    def test_accueil_expose_les_statistiques_au_superuser(self):
        Compte.objects.create_user(
            username="chef", is_staff=True, force_password_change=True
        )
        Compte.objects.create_user(
            username="inactif", is_active=False, force_password_change=True
        )
        # « root » : superuser actif, sans forçage ; « chef » : structure.
        reponse = _client_connecte(superuser=True, staff=True, username="root").get("/")
        self.assertEqual(
            reponse.context["stats"],
            {"total": 3, "actifs": 2, "staff": 1, "mot_de_passe_a_changer": 2},
        )

    def test_accueil_utilise_le_gabarit_commun(self):
        reponse = _client_connecte().get("/")
        self.assertContains(reponse, "<header")
        self.assertContains(reponse, "<footer")
        self.assertContains(reponse, "css/app.css")
        self.assertContains(reponse, "Aller au contenu")

    def test_superuser_voit_le_lien_vers_les_fiches(self):
        Compte.objects.create_user(username="jdupont")
        reponse = _client_connecte(superuser=True).get("/")
        self.assertContains(reponse, 'href="/comptes/jdupont/"')

    def test_non_superuser_ne_voit_pas_les_liens_de_fiche(self):
        Compte.objects.create_user(username="jdupont")
        for staff in (False, True):
            with self.subTest(staff=staff):
                reponse = _client_connecte(
                    staff=staff, username=f"lecteur-{staff}"
                ).get("/")
                self.assertNotContains(reponse, 'href="/comptes/jdupont/"')
                self.assertNotContains(reponse, 'href="/administration/"')

    def test_etat_vide_affiche_un_message(self):
        request = RequestFactory().get("/")
        request.user = Compte(
            username="root", is_staff=True, is_superuser=True
        )
        html = render_to_string(
            "home/index.html",
            {"comptes": [], "stats": _stats_vides()},
            request=request,
        )
        self.assertIn("Les structures créées apparaîtront ici.", html)


class AccueilRequetesTest(TestCase):
    def test_stats_superuser_ne_font_aucune_requete_supplementaire(self):
        client = _client_connecte(superuser=True)
        with CaptureQueriesContext(connection) as ctx:
            reponse = client.get("/")

        self.assertEqual(reponse.status_code, 200)
        requetes_compte = [
            requete["sql"]
            for requete in ctx.captured_queries
            if 'FROM "accounts_compte"' in requete["sql"]
        ]
        # Authentification + annuaire, puis statistiques calculées depuis la
        # liste déjà chargée.
        self.assertEqual(len(requetes_compte), 2)
        self.assertFalse(any("COUNT(" in sql for sql in requetes_compte))

    def test_stats_non_superusers_ne_comptent_que_le_total(self):
        for staff in (False, True):
            with self.subTest(staff=staff):
                Compte.objects.all().delete()
                client = _client_connecte(
                    staff=staff, username=f"lecteur-{staff}"
                )
                with CaptureQueriesContext(connection) as ctx:
                    reponse = client.get("/")

                self.assertEqual(reponse.status_code, 200)
                requetes_compte = [
                    requete["sql"]
                    for requete in ctx.captured_queries
                    if 'FROM "accounts_compte"' in requete["sql"]
                ]
                # Authentification + un seul COUNT pour le total.
                self.assertEqual(len(requetes_compte), 2)
                self.assertEqual(sum("COUNT(" in sql for sql in requetes_compte), 1)
                self.assertEqual(reponse.context["stats"], {"total": 1})

    def test_annuaire_ne_charge_pas_les_colonnes_sensibles(self):
        client = _client_connecte(superuser=True)
        with CaptureQueriesContext(connection) as ctx:
            reponse = client.get("/")

        self.assertEqual(reponse.status_code, 200)
        requete_annuaire = next(
            requete["sql"]
            for requete in ctx.captured_queries
            if 'FROM "accounts_compte"' in requete["sql"]
            and "ORDER BY" in requete["sql"]
        )
        self.assertNotIn('"password"', requete_annuaire)


class AccueilCompressionTest(TestCase):
    def test_reponse_compressee_si_le_client_accepte_gzip(self):
        client = _client_connecte()
        reponse = client.get("/", HTTP_ACCEPT_ENCODING="gzip")

        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse["Content-Encoding"], "gzip")
        contenu = gzip.decompress(reponse.content).decode()
        self.assertIn("<html", contenu)
