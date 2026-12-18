"""Version du projet et liens affichés dans le pied de page."""
import os
import tempfile
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.test import Client, TestCase, override_settings

from acces.utilitaires_tests import donner_acces
from accounts.models import Compte
from app.version import FORMAT_VERSION, lire_version, url_depot


def _client_connecte():
    compte = Compte.objects.create_user(username="lecteur")
    compte.force_password_change = False
    compte.save()
    donner_acces(
        compte, "catalogue_notices", "catalogue_exemplaires", "suivi_travaux"
    )
    client = Client()
    client.force_login(compte)
    return client


class LireVersionTest(TestCase):
    def test_version_valide(self):
        with tempfile.TemporaryDirectory() as tmp:
            fichier = Path(tmp) / "VERSION"
            fichier.write_text("1.2.3\n", encoding="utf-8")
            self.assertEqual(lire_version(fichier), "1.2.3")

    def test_version_avec_bom(self):
        with tempfile.TemporaryDirectory() as tmp:
            fichier = Path(tmp) / "VERSION"
            fichier.write_text("\ufeff1.2.3\n", encoding="utf-8")
            self.assertEqual(lire_version(fichier), "1.2.3")

    def test_fichier_absent(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(lire_version(Path(tmp) / "VERSION"), "")

    def test_formats_invalides(self):
        for contenu in ("v1.2.3", "1.2", "1.2.3.4", "01.2.3", "", "<script>"):
            with self.subTest(contenu=contenu):
                with tempfile.TemporaryDirectory() as tmp:
                    fichier = Path(tmp) / "VERSION"
                    fichier.write_text(contenu, encoding="utf-8")
                    self.assertEqual(lire_version(fichier), "")

    def test_version_commitee_est_valide(self):
        version = lire_version(settings.VERSION_FILE)
        self.assertRegex(version, FORMAT_VERSION)


class LireVersionCacheTest(TestCase):
    def test_ne_relit_pas_un_fichier_inchange(self):
        with tempfile.TemporaryDirectory() as tmp:
            fichier = Path(tmp) / "VERSION"
            fichier.write_text("1.2.3\n", encoding="utf-8")
            original = Path.read_text
            appels = []

            def read_text_compte(chemin, *args, **kwargs):
                appels.append(chemin)
                return original(chemin, *args, **kwargs)

            with patch.object(Path, "read_text", read_text_compte):
                self.assertEqual(lire_version(fichier), "1.2.3")
                self.assertEqual(lire_version(fichier), "1.2.3")

            self.assertEqual(len(appels), 1)

    def test_relit_apres_modification(self):
        with tempfile.TemporaryDirectory() as tmp:
            fichier = Path(tmp) / "VERSION"
            fichier.write_text("1.2.3\n", encoding="utf-8")
            self.assertEqual(lire_version(fichier), "1.2.3")

            fichier.write_text("1.2.4\n", encoding="utf-8")
            stat = fichier.stat()
            os.utime(fichier, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000))

            self.assertEqual(lire_version(fichier), "1.2.4")


class UrlDepotTest(TestCase):
    @override_settings(DEPOT_URL="https://github.com/Brechoire/MySIGB")
    def test_url_https_valide(self):
        self.assertEqual(url_depot(), "https://github.com/Brechoire/MySIGB")

    @override_settings(DEPOT_URL="https://github.com/Brechoire/MySIGB/")
    def test_slash_final_supprime(self):
        self.assertEqual(url_depot(), "https://github.com/Brechoire/MySIGB")

    @override_settings(DEPOT_URL="http://git.example.org/depot")
    def test_url_http_valide(self):
        self.assertEqual(url_depot(), "http://git.example.org/depot")

    @override_settings(DEPOT_URL="javascript:alert(1)")
    def test_scheme_dangereux_refuse(self):
        self.assertEqual(url_depot(), "")

    @override_settings(DEPOT_URL="//github.com/Brechoire/MySIGB")
    def test_url_relative_refusee(self):
        self.assertEqual(url_depot(), "")

    @override_settings(DEPOT_URL="")
    def test_url_vide(self):
        self.assertEqual(url_depot(), "")


class FooterVersionTest(TestCase):
    @staticmethod
    def _contexte(base: Path):
        return override_settings(
            BASE_DIR=base,
            VERSION_FILE=base / "VERSION",
            DEPOT_URL="https://github.com/Brechoire/MySIGB",
        )

    def test_footer_affiche_version_dernier_plan_et_depot(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "VERSION").write_text("1.2.3\n", encoding="utf-8")
            dossier_plan = base / "workflow" / "007-septieme"
            dossier_plan.mkdir(parents=True)
            (dossier_plan / "plan.md").write_text("# Septième\n", encoding="utf-8")
            with self._contexte(base):
                reponse = _client_connecte().get("/")

        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Version 1.2.3")
        self.assertContains(reponse, "Dernier plan 007")
        self.assertContains(reponse, 'href="/suivi/007-septieme/"')
        self.assertContains(reponse, 'href="https://github.com/Brechoire/MySIGB"')
        self.assertContains(reponse, 'target="_blank"')
        self.assertContains(reponse, 'rel="noopener noreferrer"')
        self.assertContains(reponse, "(nouvelle fenêtre)")

    def test_version_absente_affiche_un_repli(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            with self._contexte(base):
                reponse = _client_connecte().get("/")
        self.assertContains(reponse, "Version non renseignée")
        self.assertNotContains(reponse, "Version 0.1.0")

    def test_version_invalide_affiche_un_repli(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "VERSION").write_text("<script>alert(1)</script>", encoding="utf-8")
            with self._contexte(base):
                reponse = _client_connecte().get("/")
        self.assertContains(reponse, "Version non renseignée")
        self.assertNotContains(reponse, "<script>alert(1)</script>")

    def test_sans_plan_le_lien_est_masque(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            with self._contexte(base):
                reponse = _client_connecte().get("/")
        contenu = reponse.content.decode()
        self.assertNotIn("Dernier plan", contenu)
        self.assertNotIn('href="/suivi/0', contenu)

    @override_settings(DEPOT_URL="javascript:alert(1)")
    def test_depot_invalide_masque_le_lien(self):
        reponse = _client_connecte().get("/")
        self.assertNotContains(reponse, "Dépôt GitHub")
        self.assertNotContains(reponse, "javascript:")
