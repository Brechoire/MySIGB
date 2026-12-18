"""Tests de non-régression accessibilité (RGAA 4.1.2 AA / WCAG 2.2 AA).

Ces tests couvrent les invariants structurels que le CSS ne peut pas
garantir : langue, lien d'évitement, repères, navigation, tableaux et
formulaires. Les contrastes, le zoom et les lecteurs d'écran restent
vérifiés manuellement.
"""
from pathlib import Path

from django.conf import settings
from django.template.loader import render_to_string
from django.test import Client, SimpleTestCase, TestCase, override_settings

from acces.utilitaires_tests import donner_acces
from accounts.models import Compte
from catalogue.models import Notice


def _client(staff=False, username="lecteur", superuser=False):
    if superuser:
        compte = Compte.objects.create_superuser(
            username=username, password="Secret123!"
        )
    else:
        compte = Compte.objects.create_user(username=username)
    compte.force_password_change = False
    compte.is_staff = staff
    compte.is_superuser = superuser
    compte.save()
    if not superuser:
        donner_acces(
            compte, "catalogue_notices", "catalogue_exemplaires", "suivi_travaux"
        )
    client = Client()
    client.force_login(compte)
    return client


class StructureCommuneTest(TestCase):
    def test_base_fournit_langue_lien_evitement_et_main_focusable(self):
        reponse = _client().get("/")
        self.assertContains(reponse, '<html lang="fr"')
        self.assertContains(reponse, 'href="#contenu"')
        self.assertContains(reponse, 'id="contenu"')
        self.assertContains(reponse, 'tabindex="-1"')

    def test_navigation_principale_est_identifiee(self):
        reponse = _client().get("/")
        self.assertContains(reponse, 'aria-label="Navigation principale"')
        self.assertContains(reponse, 'aria-current="page"')

    def test_lien_evitement_cible_apres_la_navigation_mobile(self):
        contenu = _client().get("/catalogue/").content.decode()
        self.assertGreater(contenu.index('id="contenu"'), contenu.index("Menu Catalogue"))

    def test_sidebar_ne_presente_pas_les_fonctions_a_venir_comme_controles(self):
        reponse = _client().get("/catalogue/")
        self.assertNotContains(reponse, 'aria-disabled="true"')

    def test_sidebar_regroupe_les_fonctions_a_venir(self):
        reponse = _client().get("/catalogue/")
        self.assertContains(reponse, "Fonctionnalités à venir")


class AccueilAccessibiliteTest(TestCase):
    def test_accueil_a_un_seul_titre_h1(self):
        reponse = _client().get("/")
        self.assertEqual(reponse.content.decode().count("<h1"), 1)

    def test_accueil_propose_des_acces_rapides(self):
        reponse = _client().get("/")
        self.assertContains(reponse, "Accès rapides")
        self.assertContains(reponse, 'href="/catalogue/"')

    def test_accueil_liste_les_comptes_dans_un_tableau(self):
        Compte.objects.create_user(username="jdupont", first_name="Jeanne", last_name="Dupont")
        reponse = _client(superuser=True, username="root").get("/")
        self.assertContains(reponse, "<table")
        self.assertContains(reponse, "Liste des structures enregistrées")
        self.assertContains(reponse, 'scope="col"')

    def test_accueil_masque_le_tableau_des_comptes_aux_non_superusers(self):
        Compte.objects.create_user(username="jdupont", first_name="Jeanne", last_name="Dupont")
        for staff in (False, True):
            with self.subTest(staff=staff):
                reponse = _client(staff=staff, username=f"lecteur-{staff}").get("/")
                self.assertNotContains(reponse, "<table")
                self.assertNotContains(reponse, "jdupont")


class FormulaireAccessibiliteTest(TestCase):
    def test_connexion_indique_les_champs_obligatoires(self):
        reponse = Client().get("/comptes/connexion/")
        self.assertContains(reponse, "Les champs marqués")
        self.assertContains(reponse, "required")

    def test_connexion_conserve_les_indications_autocomplete(self):
        reponse = Client().get("/comptes/connexion/")
        self.assertContains(reponse, 'autocomplete="username"')
        self.assertContains(reponse, 'autocomplete="current-password"')

    def test_erreur_de_connexion_est_annoncee(self):
        reponse = Client().post(
            "/comptes/connexion/",
            {"username": "inconnu", "password": "mauvais"},
        )
        self.assertContains(reponse, 'role="alert"')
        self.assertContains(reponse, 'id="id_username"')


class FocusSectionsTest(SimpleTestCase):
    def test_focus_des_elements_tabindex_negatif_reserve_au_clavier(self):
        css = (Path(settings.BASE_DIR) / "assets/css/input.css").read_text(
            encoding="utf-8"
        )
        self.assertIn(':where([tabindex="-1"]):focus-visible', css)
        self.assertNotIn(':where([tabindex="-1"]):focus {', css)


class TableauxAccessibiliteTest(TestCase):
    def test_tableau_catalogue_est_decrit_et_scrollable_au_clavier(self):
        Notice.objects.create(legacy_notice_id=1, titre="Une notice")
        reponse = _client().get("/catalogue/", {"q": "notice"})
        self.assertContains(reponse, "<caption")
        self.assertContains(reponse, 'scope="col"')
        self.assertContains(reponse, 'role="region"')
        self.assertContains(reponse, 'tabindex="0"')


class DeclarationAccessibiliteTest(TestCase):
    def test_page_accessibilite_est_presente(self):
        reponse = _client().get("/accessibilite/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Déclaration d'accessibilité")

    def test_page_accessibilite_est_accessible_sans_connexion(self):
        reponse = Client().get("/accessibilite/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Déclaration d'accessibilité")

    def test_footer_contient_le_lien_accessibilite(self):
        reponse = _client().get("/")
        self.assertContains(reponse, 'href="/accessibilite/"')


class PagesErreurTest(TestCase):
    @override_settings(DEBUG=False)
    def test_404_est_habillee_et_en_francais(self):
        reponse = _client().get("/cette-page-nexiste-pas/")
        self.assertEqual(reponse.status_code, 404)
        self.assertContains(reponse, "Page introuvable", status_code=404)
        self.assertContains(reponse, '<html lang="fr"', status_code=404)

    def test_403_est_habillee_et_en_francais(self):
        reponse = _client().get("/administration/personnalisation/")
        self.assertEqual(reponse.status_code, 403)
        self.assertContains(reponse, "Accès refusé", status_code=403)

    def test_500_est_autonome_et_en_francais(self):
        html = render_to_string("500.html")
        self.assertIn('<html lang="fr"', html)
        self.assertIn("Erreur serveur", html)

    def test_400_est_autonome_et_en_francais(self):
        html = render_to_string("400.html")
        self.assertIn('<html lang="fr"', html)
        self.assertIn("Requête invalide", html)
