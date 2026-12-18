"""Tests de l'identité du réseau."""
import shutil
import tempfile
from io import BytesIO

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from PIL import Image

from acces.utilitaires_tests import donner_acces
from accounts.models import Compte
from catalogue.models import Notice
from identite.models import IdentiteReseau


def _image(format="PNG", size=(10, 10)):
    buffer = BytesIO()
    Image.new("RGB", size, "blue").save(buffer, format=format)
    return buffer.getvalue()


def _upload(nom="logo.png", contenu=None, content_type="image/png"):
    return SimpleUploadedFile(nom, contenu or _image(), content_type=content_type)


def _grande_image():
    image = Image.effect_noise((2000, 2000), 100).convert("RGB")
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _superuser(username="root"):
    compte = Compte.objects.create_user(username=username, password="Motdepasse123!")
    compte.is_staff = True
    compte.is_superuser = True
    compte.force_password_change = False
    compte.save()
    client = Client()
    client.force_login(compte)
    return client


def _identite(
    nom="Réseau Test",
    accroche="Accroche test",
    description="Description test",
):
    identite = IdentiteReseau.charger()
    identite.nom = nom
    identite.accroche = accroche
    identite.description = description
    identite.save()
    return identite


def _client(username="lecteur"):
    compte = Compte.objects.create_user(username=username)
    compte.force_password_change = False
    compte.save()
    donner_acces(
        compte, "catalogue_notices", "catalogue_exemplaires", "suivi_travaux"
    )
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
        self.assertEqual(IdentiteReseau.charger().nom, "MySIGB")

    def test_nom_est_nettoye(self):
        _superuser().post(
            "/administration/personnalisation/", {"nom": "  Réseau  "}
        )
        self.assertEqual(IdentiteReseau.charger().nom, "Réseau")

    def test_superuser_non_staff_accede_a_la_page(self):
        compte = Compte.objects.create_user(username="root2")
        compte.is_superuser = True
        compte.force_password_change = False
        compte.save()
        client = Client()
        client.force_login(compte)
        self.assertEqual(
            client.get("/administration/personnalisation/").status_code, 200
        )

    def test_derniere_modification_est_affichee(self):
        reponse = _superuser().get("/administration/personnalisation/")
        self.assertContains(reponse, "Dernière modification")


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class LogoTest(TestCase):
    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(settings.MEDIA_ROOT, ignore_errors=True)
        super().tearDownClass()

    def test_logo_png_accepte(self):
        client = _superuser()
        client.post(
            "/administration/personnalisation/",
            {"nom": "Réseau", "logo": _upload()},
        )
        identite = IdentiteReseau.charger()
        self.assertTrue(identite.logo.name.startswith("identite/"))
        self.assertTrue(identite.logo.storage.exists(identite.logo.name))

    def test_logo_gif_refuse(self):
        reponse = _superuser().post(
            "/administration/personnalisation/",
            {
                "nom": "Réseau",
                "logo": _upload("logo.gif", _image("GIF"), "image/gif"),
            },
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "PNG, JPEG ou WebP")

    def test_logo_svg_refuse(self):
        reponse = _superuser().post(
            "/administration/personnalisation/",
            {
                "nom": "Réseau",
                "logo": SimpleUploadedFile(
                    "logo.svg", b"<svg/>", content_type="image/svg+xml"
                ),
            },
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "image valide")
        self.assertFalse(IdentiteReseau.charger().logo)

    def test_logo_jpeg_accepte(self):
        _superuser().post(
            "/administration/personnalisation/",
            {
                "nom": "Réseau",
                "logo": _upload("logo.jpg", _image("JPEG"), "image/jpeg"),
            },
        )
        self.assertTrue(IdentiteReseau.charger().logo.name.startswith("identite/"))

    def test_logo_webp_accepte(self):
        _superuser().post(
            "/administration/personnalisation/",
            {
                "nom": "Réseau",
                "logo": _upload("logo.webp", _image("WEBP"), "image/webp"),
            },
        )
        self.assertTrue(IdentiteReseau.charger().logo.name.startswith("identite/"))

    def test_logo_bmp_refuse(self):
        reponse = _superuser().post(
            "/administration/personnalisation/",
            {
                "nom": "Réseau",
                "logo": _upload("logo.bmp", _image("BMP"), "image/bmp"),
            },
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertFalse(IdentiteReseau.charger().logo)

    def test_logo_tiff_refuse(self):
        reponse = _superuser().post(
            "/administration/personnalisation/",
            {
                "nom": "Réseau",
                "logo": _upload("logo.tiff", _image("TIFF"), "image/tiff"),
            },
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertFalse(IdentiteReseau.charger().logo)

    def test_logo_contenu_invalide_refuse(self):
        reponse = _superuser().post(
            "/administration/personnalisation/",
            {
                "nom": "Réseau",
                "logo": SimpleUploadedFile(
                    "logo.png", b"pas une image", content_type="image/png"
                ),
            },
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "image valide")
        self.assertFalse(IdentiteReseau.charger().logo)

    def test_logo_trop_volumineux_refuse(self):
        contenu = _grande_image()
        self.assertGreater(len(contenu), 2 * 1024 * 1024)
        reponse = _superuser().post(
            "/administration/personnalisation/",
            {"nom": "Réseau", "logo": _upload(contenu=contenu)},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "2 Mo")

    def test_remplacement_supprime_l_ancien_fichier(self):
        client = _superuser()
        client.post(
            "/administration/personnalisation/",
            {"nom": "Réseau", "logo": _upload()},
        )
        ancien = IdentiteReseau.charger().logo.name
        with self.captureOnCommitCallbacks(execute=True):
            client.post(
                "/administration/personnalisation/",
                {"nom": "Réseau", "logo": _upload("nouveau.png")},
            )
        identite = IdentiteReseau.charger()
        self.assertTrue(identite.logo)
        self.assertNotEqual(identite.logo.name, ancien)
        self.assertTrue(identite.logo.storage.exists(identite.logo.name))
        self.assertFalse(identite.logo.storage.exists(ancien))

    def test_edition_texte_conserve_le_logo(self):
        client = _superuser()
        client.post(
            "/administration/personnalisation/",
            {"nom": "Réseau", "logo": _upload()},
        )
        ancien = IdentiteReseau.charger().logo.name
        client.post(
            "/administration/personnalisation/",
            {"nom": "Réseau renommé", "accroche": "Nouvelle accroche"},
        )
        identite = IdentiteReseau.charger()
        self.assertEqual(identite.nom, "Réseau renommé")
        self.assertEqual(identite.logo.name, ancien)
        self.assertTrue(identite.logo.storage.exists(ancien))

    def test_nouveau_logo_et_suppression_le_nouveau_gagne(self):
        client = _superuser()
        client.post(
            "/administration/personnalisation/",
            {"nom": "Réseau", "logo": _upload("ancien.png")},
        )
        ancien = IdentiteReseau.charger().logo.name
        with self.captureOnCommitCallbacks(execute=True):
            client.post(
                "/administration/personnalisation/",
                {
                    "nom": "Réseau",
                    "logo": _upload("nouveau.png"),
                    "supprimer_logo": "on",
                },
            )
        identite = IdentiteReseau.charger()
        self.assertTrue(identite.logo)
        self.assertNotEqual(identite.logo.name, ancien)
        self.assertTrue(identite.logo.storage.exists(identite.logo.name))
        self.assertFalse(identite.logo.storage.exists(ancien))

    def test_erreur_validation_ne_montre_pas_le_logo_non_enregistre(self):
        client = _superuser()
        client.post(
            "/administration/personnalisation/",
            {"nom": "Réseau", "logo": _upload("ancien.png")},
        )
        ancien = IdentiteReseau.charger().logo.name
        reponse = client.post(
            "/administration/personnalisation/",
            {"nom": "   ", "logo": _upload("nouveau.png")},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.context["identite"].logo.name, ancien)
        self.assertContains(reponse, ancien)
        self.assertNotContains(reponse, "nouveau.png")
        self.assertEqual(IdentiteReseau.charger().logo.name, ancien)

    def test_erreur_sans_logo_n_affiche_pas_d_apercu(self):
        reponse = _superuser().post(
            "/administration/personnalisation/",
            {"nom": "   ", "logo": _upload()},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertNotContains(reponse, "Logo actuel")
        self.assertFalse(IdentiteReseau.charger().logo)

    def test_supprimer_logo(self):
        client = _superuser()
        client.post(
            "/administration/personnalisation/",
            {"nom": "Réseau", "logo": _upload()},
        )
        ancien = IdentiteReseau.charger().logo.name
        with self.captureOnCommitCallbacks(execute=True):
            client.post(
                "/administration/personnalisation/",
                {"nom": "Réseau", "supprimer_logo": "on"},
            )
        identite = IdentiteReseau.charger()
        self.assertFalse(identite.logo)
        self.assertFalse(identite.logo.storage.exists(ancien))


class IdentiteGabaritsTest(TestCase):
    def test_titres_et_textes_utilisent_l_identite(self):
        _identite()
        anonyme = Client()
        self.assertContains(
            anonyme.get("/comptes/connexion/"),
            "<title>Connexion — Réseau Test</title>",
            html=True,
        )
        self.assertContains(
            anonyme.get("/comptes/connexion/"), "accéder à Réseau Test"
        )
        client = _client()
        self.assertContains(
            client.get("/"), "<title>Accueil — Réseau Test</title>", html=True
        )
        self.assertContains(client.get("/"), "Bienvenue sur Réseau Test")
        self.assertContains(
            client.get("/catalogue/"),
            "<title>Catalogue - Réseau Test</title>",
            html=True,
        )
        self.assertContains(
            client.get("/catalogue/exemplaires/"),
            "<title>Exemplaires - Catalogue - Réseau Test</title>",
            html=True,
        )
        Notice.objects.create(legacy_notice_id=1, titre="Titre test")
        self.assertContains(
            client.get("/catalogue/1/"),
            "<title>Titre test - Catalogue - Réseau Test</title>",
            html=True,
        )
        self.assertContains(
            client.get("/suivi/"),
            "<title>Suivi - Réseau Test</title>",
            html=True,
        )
        self.assertContains(client.get("/suivi/017-identite-reseau/"), "Suivi - Réseau Test")
        staff = _superuser(username="chef")
        self.assertContains(
            staff.get("/administration/"),
            "<title>Administration — Réseau Test</title>",
            html=True,
        )
        self.assertContains(
            staff.get("/administration/personnalisation/"),
            "<title>Personnalisation — Réseau Test</title>",
            html=True,
        )
        self.assertContains(
            staff.get("/comptes/lecteur/"),
            "<title>Fiche de lecteur — Réseau Test</title>",
            html=True,
        )

    @override_settings(DEPOT_URL="")
    def test_header_et_footer_utilisent_l_identite(self):
        # L'URL par défaut du dépôt contient « MySIGB » : la neutraliser pour
        # vérifier que l'identité remplace bien le nom par défaut dans l'UI.
        _identite()
        reponse = _client().get("/")
        for texte in ("Réseau Test", "Accroche test", "Description test"):
            self.assertContains(reponse, texte)
        self.assertNotContains(reponse, "MySIGB")

    def test_accroche_et_description_vides_sont_masquees(self):
        _identite(accroche="", description="")
        reponse = _client().get("/")
        self.assertEqual(reponse.status_code, 200)
        self.assertNotContains(reponse, "Gestion de bibliothèque")
        self.assertNotContains(reponse, "Système intégré")
        self.assertNotContains(reponse, 'name="description"')

    def test_icone_livre_sans_logo(self):
        identite = _identite()
        identite.logo = ""
        identite.save()
        reponse = _client().get("/")
        self.assertNotContains(reponse, "/media/identite/")
        self.assertNotContains(reponse, "<img")

    def test_logo_affiche_dans_le_header(self):
        identite = _identite()
        identite.logo.name = "identite/logo.png"
        identite.save()
        reponse = _client().get("/")
        self.assertContains(reponse, "/media/identite/logo.png")
        self.assertContains(reponse, "<img")


class AdminIdentiteTest(TestCase):
    def test_login_admin_affiche_le_nom_du_reseau(self):
        _identite()
        reponse = Client().get("/admin/login/")
        self.assertContains(reponse, "Réseau Test")
        self.assertNotContains(reponse, "Django administration")

    def test_admin_affiche_le_nom_du_reseau(self):
        _identite()
        reponse = _superuser().get("/admin/")
        self.assertContains(reponse, "Réseau Test")
