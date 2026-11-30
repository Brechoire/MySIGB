from django.contrib.auth.models import AnonymousUser
from django.core.cache import cache
from django.http import HttpResponse
from django.test import Client, RequestFactory, TestCase, override_settings

from accounts.middleware import ConnexionRequiseMiddleware, ForcePasswordChangeMiddleware
from accounts.models import Compte


def _connecte(username="lecteur", staff=False):
    compte = Compte.objects.create_user(username=username)
    compte.force_password_change = False
    compte.is_staff = staff
    compte.save()
    client = Client()
    client.force_login(compte)
    return client


class AccesRestreintTest(TestCase):
    def test_accueil_anonyme_redirige_connexion(self):
        reponse = Client().get("/")
        self.assertRedirects(reponse, "/comptes/connexion/?next=/")

    def test_suivi_anonyme_redirige_connexion(self):
        reponse = Client().get("/suivi/")
        self.assertRedirects(reponse, "/comptes/connexion/?next=/suivi/")

    def test_connexion_reste_publique(self):
        reponse = Client().get("/comptes/connexion/")
        self.assertEqual(reponse.status_code, 200)

    def test_admin_login_reste_public(self):
        reponse = Client().get("/admin/login/")
        self.assertEqual(reponse.status_code, 200)

    def test_staff_force_ne_contourne_pas_admin(self):
        compte = Compte.objects.create_user(username="chef", password="Secret123!")
        compte.force_password_change = True
        compte.is_staff = True
        compte.save()
        client = Client()
        client.force_login(compte)

        reponse = client.get("/admin/")

        self.assertRedirects(reponse, "/comptes/mot-de-passe/")

    def test_robots_public_et_interdit_tout(self):
        reponse = Client().get("/robots.txt")
        self.assertEqual(reponse.status_code, 200)
        self.assertIn("Disallow: /", reponse.content.decode())

    def test_entete_anti_indexation(self):
        reponse = Client().get("/comptes/connexion/")
        self.assertEqual(reponse["X-Robots-Tag"], "noindex, nofollow")

    def test_redirection_anonyme_porte_anti_indexation(self):
        reponse = Client().get("/")
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(reponse["X-Robots-Tag"], "noindex, nofollow")

    def test_redirection_forcage_porte_anti_indexation(self):
        compte = Compte.objects.create_user(username="chef", password="Secret123!")
        compte.force_password_change = True
        compte.save()
        client = Client()
        client.force_login(compte)
        reponse = client.get("/admin/")
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(reponse["X-Robots-Tag"], "noindex, nofollow")


class LimitationTentativesTest(TestCase):
    """Brute-force ralenti sur les 3 portes (429 + Retry-After, sans log de secret)."""

    def setUp(self):
        cache.clear()
        self.compte = Compte.objects.create_user(username="victime", password="Secret123!")
        self.compte.force_password_change = False
        self.compte.save()

    def tearDown(self):
        cache.clear()

    @override_settings(RATELIMIT_CONNEXION="3/m")
    def test_connexion_bloquee_apres_trop_de_tentatives(self):
        client = Client()
        for _ in range(3):
            reponse = client.post("/comptes/connexion/", {
                "username": "victime", "password": "mauvais",
            })
            self.assertEqual(reponse.status_code, 200)
        reponse = client.post("/comptes/connexion/", {
            "username": "victime", "password": "mauvais",
        })
        self.assertEqual(reponse.status_code, 429)
        self.assertIn("Retry-After", reponse)
        self.assertContains(reponse, "Trop de tentatives", status_code=429)
        self.assertTrue(self.compte.check_password("Secret123!"))

    @override_settings(RATELIMIT_MOT_DE_PASSE="3/m")
    def test_mot_de_passe_bloque_apres_trop_de_tentatives(self):
        client = Client()
        client.force_login(self.compte)
        donnees = {
            "old_password": "mauvais",
            "new_password1": "Nouveau-Secret456!",
            "new_password2": "Nouveau-Secret456!",
        }
        for _ in range(3):
            reponse = client.post("/comptes/mot-de-passe/", donnees)
            self.assertEqual(reponse.status_code, 200)
        reponse = client.post("/comptes/mot-de-passe/", donnees)
        self.assertEqual(reponse.status_code, 429)
        self.assertIn("Retry-After", reponse)
        self.assertTrue(self.compte.check_password("Secret123!"))

    @override_settings(RATELIMIT_ADMIN="3/m")
    def test_admin_login_bloque_apres_trop_de_tentatives(self):
        client = Client()
        for _ in range(3):
            reponse = client.post("/admin/login/", {
                "username": "victime", "password": "mauvais", "next": "/admin/",
            })
            self.assertEqual(reponse.status_code, 200)
        reponse = client.post("/admin/login/", {
            "username": "victime", "password": "mauvais", "next": "/admin/",
        })
        self.assertEqual(reponse.status_code, 429)

    def test_connexion_normale_non_bloquee_sous_le_seuil(self):
        client = Client()
        reponse = client.post("/comptes/connexion/", {
            "username": "victime", "password": "Secret123!",
        })
        self.assertEqual(reponse.status_code, 302)


class CompteDetailTest(TestCase):
    def test_anonyme_redirige_vers_connexion(self):
        reponse = Client().get("/comptes/jdupont/")
        self.assertRedirects(reponse, "/comptes/connexion/?next=/comptes/jdupont/")

    def test_non_staff_redirige(self):
        client = _connecte(username="lecteur")
        reponse = client.get("/comptes/jdupont/")
        self.assertEqual(reponse.status_code, 302)

    def test_staff_voit_toutes_les_informations(self):
        Compte.objects.create_user(
            username="jdupont", first_name="Jeanne", last_name="Dupont",
            langue="fr", legacy_userid=7, legacy_rights=16,
        )
        client = _connecte(username="chef", staff=True)
        reponse = client.get("/comptes/jdupont/")
        self.assertEqual(reponse.status_code, 200)
        contenu = reponse.content.decode()
        for attendu in ["jdupont", "Jeanne", "Dupont", "7", "16", "Pagination", "Catalogage"]:
            self.assertIn(attendu, contenu)
        self.assertContains(reponse, "<table>")
        self.assertContains(reponse, "<caption>Catalogage</caption>", html=True)

    def test_detail_ne_montre_jamais_le_mot_de_passe(self):
        cible = Compte.objects.create_user(username="jdupont", password="Secret123!")
        client = _connecte(username="chef", staff=True)
        reponse = client.get("/comptes/jdupont/")
        self.assertNotContains(reponse, cible.password)

    def test_detail_inexistant_repond_404(self):
        client = _connecte(username="chef", staff=True)
        reponse = client.get("/comptes/inconnu/")
        self.assertEqual(reponse.status_code, 404)


class MediasIdentiteAccessiblesTest(TestCase):
    def test_logo_accessible_sans_connexion(self):
        middleware = ConnexionRequiseMiddleware(lambda request: HttpResponse("ok"))
        request = RequestFactory().get("/media/identite/logo.png")
        request.user = AnonymousUser()
        self.assertEqual(middleware(request).status_code, 200)

    def test_autre_media_reste_protege(self):
        middleware = ConnexionRequiseMiddleware(lambda request: HttpResponse("ok"))
        request = RequestFactory().get("/media/autre/fichier.pdf")
        request.user = AnonymousUser()
        self.assertEqual(middleware(request).status_code, 302)

    def test_logo_accessible_pendant_changement_mdp(self):
        middleware = ForcePasswordChangeMiddleware(lambda request: HttpResponse("ok"))
        request = RequestFactory().get("/media/identite/logo.png")
        request.user = Compte(username="agent", force_password_change=True)
        self.assertEqual(middleware(request).status_code, 200)

    def test_traversee_depuis_media_identite_reste_protegee(self):
        middleware = ConnexionRequiseMiddleware(lambda request: HttpResponse("ok"))
        request = RequestFactory().get("/media/identite/../autre/fichier.pdf")
        request.user = AnonymousUser()
        self.assertEqual(middleware(request).status_code, 302)

    def test_prefixe_similaire_reste_protege(self):
        middleware = ConnexionRequiseMiddleware(lambda request: HttpResponse("ok"))
        request = RequestFactory().get("/media/identite2/logo.png")
        request.user = AnonymousUser()
        self.assertEqual(middleware(request).status_code, 302)

    def test_traversee_pendant_changement_mdp_reste_protegee(self):
        middleware = ForcePasswordChangeMiddleware(lambda request: HttpResponse("ok"))
        request = RequestFactory().get("/media/identite/../autre/fichier.pdf")
        request.user = Compte(username="agent", force_password_change=True)
        self.assertEqual(middleware(request).status_code, 302)
