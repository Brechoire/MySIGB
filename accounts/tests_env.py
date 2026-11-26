"""Tests du chargeur de fichier .env (sans dépendance)."""
import tempfile
from pathlib import Path

from django.test import SimpleTestCase

from app.env import charger_env


class ChargerEnvTest(SimpleTestCase):
    def _ecrire(self, contenu: str) -> Path:
        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        chemin = Path(dossier.name) / ".env"
        chemin.write_text(contenu, encoding="utf-8")
        return chemin

    def test_charge_les_variables(self):
        env = {}
        charger_env(self._ecrire("DJANGO_DEBUG=False\nDJANGO_SECRET_KEY=abc\n"), env)
        self.assertEqual(env["DJANGO_DEBUG"], "False")
        self.assertEqual(env["DJANGO_SECRET_KEY"], "abc")

    def test_ne_surcharge_pas_les_variables_existantes(self):
        env = {"DJANGO_DEBUG": "True"}
        charger_env(self._ecrire("DJANGO_DEBUG=False\n"), env)
        self.assertEqual(env["DJANGO_DEBUG"], "True")

    def test_ignore_commentaires_lignes_vides_et_invalides(self):
        env = {}
        charger_env(
            self._ecrire("# commentaire\n\npas_une_variable\nCLE=valeur\n"),
            env,
        )
        self.assertEqual(env, {"CLE": "valeur"})

    def test_gere_export_et_guillemets(self):
        env = {}
        charger_env(self._ecrire("export CLE=\"valeur\"\n"), env)
        self.assertEqual(env["CLE"], "valeur")

    def test_fichier_absent_ne_plante_pas(self):
        env = {}
        charger_env(Path("/tmp/inexistant-mysigb-env-test"), env)
        self.assertEqual(env, {})
