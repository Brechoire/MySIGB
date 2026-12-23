from unittest.mock import patch

from django.contrib.auth.models import AnonymousUser
from django.core.cache import cache
from django.http import HttpResponse
from django.test import Client, RequestFactory, TestCase, override_settings

from accounts.middleware import (
    ConnexionRequiseMiddleware,
    ForcePasswordChangeMiddleware,
)
from accounts.models import Compte


def _connecte(username="lecteur", staff=False, superuser=False):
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


class AdminDjangoReserveSuperuserTest(TestCase):
    def setUp(self):
        cache.clear()

    def tearDown(self):
        cache.clear()

    def _staff(self):
        compte = Compte.objects.create_user(
            username="chef-admin", password="Secret123!"
        )
        compte.force_password_change = False
        compte.is_staff = True
        compte.save()
        return compte

    def _root(self, staff=False):
        compte = Compte.objects.create_superuser(
            username="root-admin", password="Secret123!"
        )
        compte.force_password_change = False
        compte.is_staff = staff
        compte.save()
        return compte

    def test_staff_non_superuser_ne_peut_pas_ouvrir_admin(self):
        staff = self._staff()
        client = Client()
        client.force_login(staff)
        reponse = client.get("/admin/")
        self.assertEqual(reponse.status_code, 302)
        self.assertIn("/admin/login/", reponse["Location"])
        self.assertEqual(client.get("/admin/accounts/compte/").status_code, 302)

    def test_connexion_admin_refusee_pour_staff_non_superuser(self):
        self._staff()
        client = Client()
        reponse = client.post(
            "/admin/login/",
            {
                "username": "chef-admin",
                "password": "Secret123!",
                "next": "/admin/",
            },
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "superadministrateur")
        self.assertEqual(client.get("/admin/").status_code, 302)

    def test_superuser_non_staff_accede_a_ladmin(self):
        self._root(staff=False)
        client = Client()
        reponse = client.post(
            "/admin/login/",
            {
                "username": "root-admin",
                "password": "Secret123!",
                "next": "/admin/",
            },
        )
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(reponse["Location"], "/admin/")
        self.assertEqual(client.get("/admin/").status_code, 200)


class LimitationTentativesTest(TestCase):
    """Brute-force ralenti sur les 3 portes (429 + Retry-After, sans log de secret)."""

    def setUp(self):
        cache.clear()
        # Fige la fenêtre du limiteur : sinon les 4 requêtes peuvent chevaucher
        # un changement de minute et repartir sur un compteur neuf.
        fenetre = patch(
            "django_ratelimit.core._get_window",
            return_value=1_700_000_060,
        )
        fenetre.start()
        self.addCleanup(fenetre.stop)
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

    def test_non_superuser_refuse(self):
        for staff in (False, True):
            with self.subTest(staff=staff):
                client = _connecte(username=f"lecteur-{staff}", staff=staff)
                reponse = client.get("/comptes/jdupont/")
                self.assertEqual(reponse.status_code, 403)

    def test_staff_voit_toutes_les_informations(self):
        Compte.objects.create_user(
            username="jdupont", first_name="Jeanne", last_name="Dupont",
            langue="fr", legacy_userid=7, legacy_rights=16,
        )
        client = _connecte(username="chef", staff=True, superuser=True)
        reponse = client.get("/comptes/jdupont/")
        self.assertEqual(reponse.status_code, 200)
        contenu = reponse.content.decode()
        for attendu in ["jdupont", "Jeanne", "Dupont", "7", "16", "Pagination", "Catalogage"]:
            self.assertIn(attendu, contenu)
        self.assertContains(reponse, "<table>")
        self.assertContains(reponse, "Détail Catalogage")

    def test_detail_ne_montre_jamais_le_mot_de_passe(self):
        cible = Compte.objects.create_user(username="jdupont", password="Secret123!")
        client = _connecte(username="chef", staff=True, superuser=True)
        reponse = client.get("/comptes/jdupont/")
        self.assertNotContains(reponse, cible.password)

    def test_detail_inexistant_repond_404(self):
        client = _connecte(username="chef", staff=True, superuser=True)
        reponse = client.get("/comptes/inconnu/")
        self.assertEqual(reponse.status_code, 404)

    def test_fiche_affiche_la_localisation_de_rattachement(self):
        from catalogue.models import Site

        site = Site.objects.create(legacy_idlocation=5, libelle="Médiathèque test")
        Compte.objects.create_user(username="jdupont", site=site)
        client = _connecte(username="chef", staff=True, superuser=True)
        reponse = client.get("/comptes/jdupont/")
        self.assertContains(reponse, "Localisation de rattachement")
        self.assertContains(reponse, "Médiathèque test")

    def test_fiche_affiche_le_fil_et_la_carte_profil(self):
        Compte.objects.create_user(
            username="jdupont", first_name="Jeanne", last_name="Dupont",
        )
        client = _connecte(username="chef", staff=True, superuser=True)
        reponse = client.get("/comptes/jdupont/")
        self.assertContains(reponse, 'aria-label="Fil d\'Ariane"')
        self.assertContains(reponse, 'aria-current="page"')
        self.assertContains(reponse, "Informations du compte")
        self.assertContains(reponse, "Préférences de travail")
        self.assertContains(reponse, "Jeanne Dupont")

    def test_fiche_affiche_les_badges_et_resumes_lisibles(self):
        Compte.objects.create_user(username="jdupont")
        client = _connecte(username="chef", staff=True, superuser=True)
        reponse = client.get("/comptes/jdupont/")
        self.assertContains(reponse, "Agent")
        self.assertContains(reponse, "Actif")
        self.assertContains(reponse, "Mot de passe à changer")
        self.assertContains(reponse, "par page")
        self.assertContains(reponse, "réglages par défaut")
        self.assertContains(reponse, "Créé le")
        # Valeurs booléennes brutes jamais exposées telles quelles.
        self.assertNotContains(reponse, ">True<")
        self.assertNotContains(reponse, ">False<")

    def test_fiche_affiche_le_badge_structure_pour_un_compte_staff(self):
        Compte.objects.create_user(username="biblio")
        cible = Compte.objects.get(username="biblio")
        cible.is_staff = True
        cible.save()
        client = _connecte(username="chef", staff=True, superuser=True)
        reponse = client.get("/comptes/biblio/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Structure")
        self.assertNotContains(reponse, "Superadministrateur")

    def test_fiche_affiche_le_badge_administrateur_pour_un_superuser(self):
        Compte.objects.create_superuser(username="root", password="Secret123!")
        client = _connecte(username="chef", staff=True, superuser=True)
        reponse = client.get("/comptes/root/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Administrateur")
        self.assertNotContains(reponse, "Superadministrateur")

    def test_accueil_affiche_les_nouveaux_libelles_de_role(self):
        cible = Compte.objects.create_user(username="biblio")
        cible.is_staff = True
        cible.save()
        Compte.objects.create_superuser(username="root", password="Secret123!")
        client = _connecte(username="chef", staff=True, superuser=True)
        reponse = client.get("/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Structures enregistrées")
        self.assertContains(reponse, "Structure")
        self.assertContains(reponse, "Administrateur")
        self.assertNotContains(reponse, "Superadministrateur")

    def test_fiche_propose_le_retour_annuaire_et_ladmin(self):
        cible = Compte.objects.create_user(username="jdupont")
        client = _connecte(username="chef", staff=True, superuser=True)
        reponse = client.get("/comptes/jdupont/")
        self.assertContains(reponse, 'href="/#comptes"')
        self.assertContains(reponse, "Retour à l'annuaire")
        self.assertContains(
            reponse, f"/admin/accounts/compte/{cible.pk}/change/"
        )

    def test_fiche_replie_les_preferences_en_trois_details(self):
        Compte.objects.create_user(username="jdupont")
        client = _connecte(username="chef", staff=True, superuser=True)
        reponse = client.get("/comptes/jdupont/")
        # La page compte aussi les <details> de la sidebar mobile/desktop :
        # on vérifie les trois rubriques via leurs tableaux détaillés.
        self.assertContains(reponse, "<table", count=3)
        self.assertContains(reponse, "Pagination")
        self.assertContains(reponse, "Affichage")
        self.assertContains(reponse, "Détail Pagination")
        self.assertContains(reponse, "Détail Affichage")
        self.assertContains(reponse, "Détail Catalogage")
        self.assertContains(reponse, 'scope="row"')

    def test_fiche_expose_des_infobulles_accessibles_et_le_script(self):
        Compte.objects.create_user(username="jdupont", legacy_rights=16)
        client = _connecte(username="chef", staff=True, superuser=True)
        reponse = client.get("/comptes/jdupont/")
        self.assertContains(reponse, "data-infobulle")
        self.assertContains(reponse, 'role="tooltip"')
        self.assertContains(reponse, 'aria-expanded="false"')
        self.assertContains(reponse, "js/infobulle.js")
        self.assertContains(reponse, "defer")
        # Aide PMB : le bitmask brut est déclaré sans effet.
        self.assertContains(
            reponse, "seuls les groupes et permissions Django comptent"
        )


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
