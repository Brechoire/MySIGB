"""Tests de l'app accounts (comptes de connexion repris de PMB `users`).

Conventions : noms en français, comportements réels, aucune donnée PMB réelle
(jeu de données fictif pour la commande d'import).
"""
import importlib
import io
import tempfile
from pathlib import Path

from django.contrib import admin
from django.core.management import call_command
from django.db import IntegrityError
from django.test import Client, TestCase
from django.urls import reverse

DUMP_FICTIF = """-- MariaDB dump fictif
CREATE TABLE `users` (
  `userid` int(5) NOT NULL AUTO_INCREMENT,
  `username` varchar(100) NOT NULL DEFAULT '',
  `pwd` varchar(50) NOT NULL DEFAULT '',
  `nom` varchar(30) NOT NULL DEFAULT '',
  `prenom` varchar(30) DEFAULT NULL,
  `rights` int(8) unsigned NOT NULL DEFAULT 0,
  `user_lang` varchar(5) NOT NULL DEFAULT 'fr_FR',
  `create_dt` date NOT NULL DEFAULT '2020-01-15',
  PRIMARY KEY (`userid`)
) ENGINE=MyISAM DEFAULT CHARSET=utf8mb3;
INSERT INTO `users` VALUES (1,'jdupont','ancien_hash','Dupont','Jeanne',16,'fr_FR','2020-01-15'),(2,'pmb_api','autre_hash','API','',4,'fr_FR','2021-06-01');
"""


def _ecrire_dump_fictif() -> Path:
    tmp = Path(tempfile.mkdtemp())
    chemin = tmp / "users_fictif.sql"
    chemin.write_text(DUMP_FICTIF, encoding="utf-8")
    return chemin


def _ecrire_dump_localisations() -> Path:
    tmp = Path(tempfile.mkdtemp())
    chemin = tmp / "users_localisations.sql"
    chemin.write_text(
        "CREATE TABLE `users` (\n"
        "  `userid` int(5) NOT NULL AUTO_INCREMENT,\n"
        "  `username` varchar(100) NOT NULL DEFAULT '',\n"
        "  `nom` varchar(30) NOT NULL DEFAULT '',\n"
        "  `deflt_docs_location` int(6) unsigned DEFAULT 0,\n"
        "  PRIMARY KEY (`userid`)\n"
        ") ENGINE=MyISAM DEFAULT CHARSET=utf8mb3;\n"
        "INSERT INTO `users` VALUES "
        "(1,'lie','Nom','5'),(2,'inconnu','Nom','99'),"
        "(3,'zero','Nom','0'),(7,'existant','Nom','5');\n",
        encoding="utf-8",
    )
    return chemin


class CompteModeleTest(TestCase):
    def test_creation_avec_champs_pmb(self):
        from accounts.models import Compte
        Compte.objects.create_user(
            username="jdupont",
            first_name="Jeanne",
            last_name="Dupont",
            langue="fr",
            legacy_userid=1,
            legacy_rights=16,
        )
        relu = Compte.objects.get(username="jdupont")
        self.assertEqual(relu.first_name, "Jeanne")
        self.assertEqual(relu.last_name, "Dupont")
        self.assertEqual(relu.legacy_userid, 1)
        self.assertEqual(relu.legacy_rights, 16)
        self.assertTrue(relu.force_password_change)
        self.assertFalse(relu.has_usable_password())

    def test_username_unique(self):
        from accounts.models import Compte
        Compte.objects.create_user(username="jdupont")
        with self.assertRaises(IntegrityError):
            Compte.objects.create_user(username="jdupont")

    def test_username_limite_a_100_caracteres(self):
        from accounts.models import Compte
        champ = Compte._meta.get_field("username")
        self.assertEqual(champ.max_length, 100)

    def test_preferences_creees_automatiquement(self):
        from accounts.models import Compte
        compte = Compte.objects.create_user(username="jdupont")
        self.assertIsNotNone(compte.preferences)
        self.assertEqual(compte.preferences.nb_per_page_search, 20)
        self.assertEqual(compte.preferences.affichage_catalogue, "tableau")

    def test_migration_normalise_les_petites_tailles_de_page(self):
        from django.apps import apps

        from accounts.models import Compte

        petit = Compte.objects.create_user(username="petit")
        petit.preferences.nb_per_page_search = 4
        petit.preferences.save(update_fields=["nb_per_page_search"])
        moyen = Compte.objects.create_user(username="moyen")
        moyen.preferences.nb_per_page_search = 12
        moyen.preferences.save(update_fields=["nb_per_page_search"])
        module = importlib.import_module(
            "accounts.migrations.0003_alter_preferences_nb_per_page_search"
        )
        module.normaliser_pagination(apps, None)
        petit.preferences.refresh_from_db()
        moyen.preferences.refresh_from_db()
        self.assertEqual(petit.preferences.nb_per_page_search, 20)
        self.assertEqual(moyen.preferences.nb_per_page_search, 12)

    def test_initiales_prenom_et_nom(self):
        from accounts.models import Compte
        compte = Compte(username="jdupont", first_name="Jeanne", last_name="Dupont")
        self.assertEqual(compte.initiales, "JD")

    def test_initiales_username_si_noms_vides(self):
        from accounts.models import Compte
        compte = Compte(username="pmb_api")
        self.assertEqual(compte.initiales, "PM")

    def test_initiales_une_seule_lettre_si_un_seul_champ(self):
        from accounts.models import Compte
        compte = Compte(username="jdupont", first_name="Jeanne")
        self.assertEqual(compte.initiales, "J")

    def test_changement_de_mot_de_passe_reactive_le_forcage(self):
        from accounts.models import Compte
        compte = Compte.objects.create_user(username="jdupont", password="Secret123!")
        compte.force_password_change = False
        compte.save(update_fields=["force_password_change"])

        compte.set_password("Nouveau-Secret456!")
        compte.save()

        compte.refresh_from_db()
        self.assertTrue(compte.force_password_change)

    def test_sauvegarde_sans_changement_de_mot_de_passe_ne_force_pas(self):
        from accounts.models import Compte
        compte = Compte.objects.create_user(username="jdupont", password="Secret123!")
        compte.force_password_change = False
        compte.save(update_fields=["force_password_change"])

        compte.first_name = "Jeanne"
        compte.save()

        compte.refresh_from_db()
        self.assertFalse(compte.force_password_change)


class ImportPmbUsersTest(TestCase):
    def test_dry_run_par_defaut_necrit_rien(self):
        from accounts.models import Compte
        chemin = _ecrire_dump_fictif()
        sortie = io.StringIO()
        call_command("import_pmb_users", f"--source={chemin}", stdout=sortie)
        self.assertEqual(Compte.objects.count(), 0)
        self.assertIn("crees=0", sortie.getvalue())

    def test_apply_cree_les_comptes_sans_mot_de_passe_utilisable(self):
        from accounts.models import Compte
        chemin = _ecrire_dump_fictif()
        sortie = io.StringIO()
        call_command("import_pmb_users", f"--source={chemin}", "--apply", stdout=sortie)
        self.assertEqual(Compte.objects.count(), 2)
        jdupont = Compte.objects.get(username="jdupont")
        self.assertEqual(jdupont.first_name, "Jeanne")
        self.assertEqual(jdupont.legacy_userid, 1)
        self.assertFalse(jdupont.has_usable_password())
        self.assertTrue(jdupont.force_password_change)
        self.assertIn("crees=2", sortie.getvalue())

    def test_apply_est_idempotent(self):
        from accounts.models import Compte
        chemin = _ecrire_dump_fictif()
        call_command("import_pmb_users", f"--source={chemin}", "--apply", stdout=io.StringIO())
        sortie = io.StringIO()
        call_command("import_pmb_users", f"--source={chemin}", "--apply", stdout=sortie)
        self.assertEqual(Compte.objects.count(), 2)
        self.assertIn("crees=0", sortie.getvalue())

    def test_import_rattache_les_localisations_pmb(self):
        from accounts.models import Compte
        from catalogue.models import Site

        site = Site.objects.create(legacy_idlocation=5, libelle="Médiathèque test")
        chemin = _ecrire_dump_localisations()
        sortie = io.StringIO()
        call_command(
            "import_pmb_users", f"--source={chemin}", "--apply", stdout=sortie
        )
        self.assertEqual(Compte.objects.get(username="lie").site, site)
        self.assertIsNone(Compte.objects.get(username="inconnu").site)
        self.assertIsNone(Compte.objects.get(username="zero").site)
        texte = sortie.getvalue()
        self.assertIn("localisations=2", texte)
        self.assertIn("localisations_inconnues=1", texte)

    def test_import_met_a_jour_localisation_compte_existant(self):
        from accounts.models import Compte
        from catalogue.models import Site

        site = Site.objects.create(legacy_idlocation=5, libelle="Médiathèque test")
        compte = Compte.objects.create_user(username="existant", legacy_userid=7)
        self.assertIsNone(compte.site)
        chemin = _ecrire_dump_localisations()
        sortie = io.StringIO()
        call_command(
            "import_pmb_users", f"--source={chemin}", "--apply", stdout=sortie
        )
        compte.refresh_from_db()
        self.assertEqual(compte.site, site)
        self.assertFalse(compte.site_defini_manuellement)
        self.assertIn("existants=1", sortie.getvalue())

    def test_import_ne_remplace_pas_une_localisation_definie_manuellement(self):
        from accounts.models import Compte
        from catalogue.models import Site

        site_pmb = Site.objects.create(
            legacy_idlocation=5, libelle="Médiathèque test"
        )
        site_manuel = Site.objects.create(
            legacy_idlocation=6, libelle="Autre médiathèque"
        )
        compte = Compte.objects.create_user(
            username="existant",
            legacy_userid=7,
            site=site_manuel,
        )
        self.assertFalse(compte.site_defini_manuellement)
        # Le compte est marqué manuellement avant l'import.
        Compte.objects.filter(pk=compte.pk).update(
            site_defini_manuellement=True
        )
        chemin = _ecrire_dump_localisations()
        sortie = io.StringIO()
        call_command(
            "import_pmb_users", f"--source={chemin}", "--apply", stdout=sortie
        )
        compte.refresh_from_db()
        self.assertEqual(compte.site, site_manuel)
        self.assertTrue(compte.site_defini_manuellement)
        self.assertNotEqual(compte.site, site_pmb)
        self.assertIn("existants=1", sortie.getvalue())

    def test_import_localisations_dry_run_necrit_rien(self):
        from accounts.models import Compte
        from catalogue.models import Site

        Site.objects.create(legacy_idlocation=5, libelle="Médiathèque test")
        chemin = _ecrire_dump_localisations()
        sortie = io.StringIO()
        call_command("import_pmb_users", f"--source={chemin}", stdout=sortie)
        self.assertEqual(Compte.objects.count(), 0)
        self.assertIn("localisations=2", sortie.getvalue())

    def test_import_normalise_les_petites_tailles_de_page(self):
        from accounts.models import Compte

        tmp = Path(tempfile.mkdtemp())
        chemin = tmp / "users_pagination.sql"
        chemin.write_text(
            "CREATE TABLE `users` (\n"
            "  `userid` int(5) NOT NULL AUTO_INCREMENT,\n"
            "  `username` varchar(100) NOT NULL DEFAULT '',\n"
            "  `nb_per_page_search` int(5) NOT NULL DEFAULT '4',\n"
            "  PRIMARY KEY (`userid`)\n"
            ") ENGINE=MyISAM DEFAULT CHARSET=utf8mb3;\n"
            "INSERT INTO `users` VALUES (1,'petit',4),(2,'moyen',15);\n",
            encoding="utf-8",
        )
        call_command(
            "import_pmb_users", f"--source={chemin}", "--apply",
            stdout=io.StringIO(),
        )
        self.assertEqual(
            Compte.objects.get(username="petit").preferences.nb_per_page_search,
            20,
        )
        self.assertEqual(
            Compte.objects.get(username="moyen").preferences.nb_per_page_search,
            15,
        )

    def test_sortie_ne_contient_aucune_donnee_personnelle(self):
        chemin = _ecrire_dump_fictif()
        sortie = io.StringIO()
        call_command("import_pmb_users", f"--source={chemin}", "--apply", stdout=sortie)
        texte = sortie.getvalue()
        self.assertNotIn("jdupont", texte)
        self.assertNotIn("Dupont", texte)
        self.assertNotIn("ancien_hash", texte)

    def test_fichier_non_utf8_accent_fidelite(self):
        tmp = Path(tempfile.mkdtemp())
        chemin = tmp / "users_latin.sql"
        chemin.write_bytes(
            b"CREATE TABLE `users` (\n"
            b"  `userid` int(5) NOT NULL AUTO_INCREMENT,\n"
            b"  `username` varchar(100) NOT NULL DEFAULT '',\n"
            b"  PRIMARY KEY (`userid`)\n"
            b") ENGINE=MyISAM DEFAULT CHARSET=utf8mb3;\n"
            + b"INSERT INTO `users` VALUES (1,'caf\xe9');\n"
        )
        sortie = io.StringIO()
        call_command("import_pmb_users", f"--source={chemin}", "--apply", stdout=sortie)
        from accounts.models import Compte
        self.assertTrue(Compte.objects.filter(username="café").exists())

    def test_echappement_nouvelle_ligne_dans_le_prenom(self):
        tmp = Path(tempfile.mkdtemp())
        chemin = tmp / "users_echappe.sql"
        chemin.write_text(
            "CREATE TABLE `users` (\n"
            "  `userid` int(5) NOT NULL AUTO_INCREMENT,\n"
            "  `username` varchar(100) NOT NULL DEFAULT '',\n"
            "  `nom` varchar(30) NOT NULL DEFAULT '',\n"
            "  `prenom` varchar(30) DEFAULT NULL,\n"
            "  PRIMARY KEY (`userid`)\n"
            ") ENGINE=MyISAM;\n"
            "INSERT INTO `users` VALUES (1,'jdupont','Dupont','Ligne1\\nLigne2');\n",
            encoding="utf-8",
        )
        call_command(
            "import_pmb_users", f"--source={chemin}", "--apply", stdout=io.StringIO()
        )
        from accounts.models import Compte
        self.assertEqual(
            Compte.objects.get(username="jdupont").first_name, "Ligne1\nLigne2"
        )

    def test_insert_multiligne(self):
        tmp = Path(tempfile.mkdtemp())
        chemin = tmp / "users_multiligne.sql"
        chemin.write_text(
            "CREATE TABLE `users` (\n"
            "  `userid` int(5) NOT NULL AUTO_INCREMENT,\n"
            "  `username` varchar(100) NOT NULL DEFAULT '',\n"
            "  `nom` varchar(30) NOT NULL DEFAULT '',\n"
            "  `prenom` varchar(30) DEFAULT NULL,\n"
            "  PRIMARY KEY (`userid`)\n"
            ") ENGINE=MyISAM;\n"
            "INSERT INTO `users` VALUES (1,'jdupont','Dupont','Jeanne'),\n"
            "(2,'pmartin','Martin','Paul');\n",
            encoding="utf-8",
        )
        call_command(
            "import_pmb_users", f"--source={chemin}", "--apply", stdout=io.StringIO()
        )
        from accounts.models import Compte
        self.assertEqual(Compte.objects.count(), 2)

    def test_colonnes_explicites_inversees(self):
        tmp = Path(tempfile.mkdtemp())
        chemin = tmp / "users_colonnes.sql"
        chemin.write_text(
            "CREATE TABLE `users` (\n"
            "  `userid` int(5) NOT NULL AUTO_INCREMENT,\n"
            "  `username` varchar(100) NOT NULL DEFAULT '',\n"
            "  `nom` varchar(30) NOT NULL DEFAULT '',\n"
            "  `prenom` varchar(30) DEFAULT NULL,\n"
            "  PRIMARY KEY (`userid`)\n"
            ") ENGINE=MyISAM;\n"
            "INSERT INTO `users` (`prenom`,`userid`,`username`) "
            "VALUES ('Jeanne',1,'jdupont');\n",
            encoding="utf-8",
        )
        call_command(
            "import_pmb_users", f"--source={chemin}", "--apply", stdout=io.StringIO()
        )
        from accounts.models import Compte
        compte = Compte.objects.get(username="jdupont")
        self.assertEqual(compte.first_name, "Jeanne")
        self.assertEqual(compte.legacy_userid, 1)

    def test_instruction_ignoree_puis_insert_sur_la_meme_ligne(self):
        tmp = Path(tempfile.mkdtemp())
        chemin = tmp / "users_meme_ligne.sql"
        chemin.write_text(
            "CREATE TABLE `users` (\n"
            "  `userid` int(5) NOT NULL AUTO_INCREMENT,\n"
            "  `username` varchar(100) NOT NULL DEFAULT '',\n"
            "  PRIMARY KEY (`userid`)\n"
            ") ENGINE=MyISAM;\n"
            "SET NAMES utf8mb4; INSERT INTO `users` VALUES (1,'jdupont');\n",
            encoding="utf-8",
        )
        sortie = io.StringIO()
        call_command(
            "import_pmb_users", f"--source={chemin}", "--apply", stdout=sortie
        )
        from accounts.models import Compte
        self.assertTrue(Compte.objects.filter(username="jdupont").exists())
        self.assertIn("lus=1", sortie.getvalue())

    def test_ligne_binaire_autre_table_ignoree_proprement(self):
        tmp = Path(tempfile.mkdtemp())
        chemin = tmp / "users_binaire.sql"
        chemin.write_bytes(
            b"INSERT INTO `autre` VALUES (1,'\x89\x9d binaire');\n"
            + b"CREATE TABLE `users` (\n"
            b"  `userid` int(5) NOT NULL AUTO_INCREMENT,\n"
            b"  `username` varchar(100) NOT NULL DEFAULT '',\n"
            b"  PRIMARY KEY (`userid`)\n"
            b") ENGINE=MyISAM DEFAULT CHARSET=utf8mb3;\n"
            + b"INSERT INTO `users` VALUES (1,'jdupont');\n"
        )
        sortie = io.StringIO()
        call_command("import_pmb_users", f"--source={chemin}", "--apply", stdout=sortie)
        from accounts.models import Compte
        self.assertTrue(Compte.objects.filter(username="jdupont").exists())
        self.assertIn("lus=1", sortie.getvalue())


class ConnexionVuesTest(TestCase):
    def test_page_connexion_repond_200(self):
        reponse = Client().get("/comptes/connexion/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "<fieldset>")

    def test_compte_force_doitchanger_son_mot_de_passe(self):
        from accounts.models import Compte
        compte = Compte.objects.create_user(username="jdupont", password="Secret123!")
        compte.force_password_change = True
        compte.save()
        client = Client()
        client.force_login(compte)
        reponse = client.get("/")
        self.assertRedirects(reponse, "/comptes/mot-de-passe/")

    def test_header_connecte_propose_le_changement_de_mot_de_passe(self):
        from accounts.models import Compte
        compte = Compte.objects.create_user(username="jdupont", password="Secret123!")
        compte.force_password_change = False
        compte.save()
        client = Client()
        client.force_login(compte)
        reponse = client.get("/")
        self.assertContains(reponse, 'href="/comptes/mot-de-passe/"')

    def test_changement_mot_de_passe_leve_le_forcage(self):
        from accounts.models import Compte
        compte = Compte.objects.create_user(username="jdupont", password="Secret123!")
        compte.force_password_change = True
        compte.save()
        client = Client()
        client.force_login(compte)
        reponse = client.post("/comptes/mot-de-passe/", {
            "old_password": "Secret123!",
            "new_password1": "Nouveau-Secret456!",
            "new_password2": "Nouveau-Secret456!",
        })
        self.assertEqual(reponse.status_code, 302)
        compte.refresh_from_db()
        self.assertFalse(compte.force_password_change)

    def test_nouveau_mot_de_passe_doit_differer_de_lancien(self):
        from accounts.models import Compte
        compte = Compte.objects.create_user(username="jdupont", password="Secret123!")
        compte.force_password_change = True
        compte.save()
        client = Client()
        client.force_login(compte)

        reponse = client.post("/comptes/mot-de-passe/", {
            "old_password": "Secret123!",
            "new_password1": "Secret123!",
            "new_password2": "Secret123!",
        })

        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "différent")
        compte.refresh_from_db()
        self.assertTrue(compte.force_password_change)
        self.assertTrue(compte.check_password("Secret123!"))

    def test_deconnexion_en_post(self):
        from accounts.models import Compte
        compte = Compte.objects.create_user(username="jdupont", password="Secret123!")
        compte.force_password_change = False
        compte.save()
        client = Client()
        client.force_login(compte)
        reponse = client.post("/comptes/deconnexion/")
        self.assertEqual(reponse.status_code, 302)


class MotDePasseDynamiqueTest(TestCase):
    def _client_connecte(self):
        from accounts.models import Compte
        compte = Compte.objects.create_user(
            username="jdupont",
            password="Secret123!",
            first_name="Jeanne",
            last_name="Dupont",
            email="jeanne.dupont@example.fr",
        )
        compte.force_password_change = False
        compte.save()
        client = Client()
        client.force_login(compte)
        return client

    def test_page_contient_la_checklist_dynamique(self):
        reponse = self._client_connecte().get("/comptes/mot-de-passe/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "data-checklist")
        self.assertContains(reponse, 'data-regle="longueur"')
        self.assertContains(reponse, 'data-regle="numerique"')
        self.assertContains(reponse, 'data-regle="similarite"')
        self.assertContains(reponse, 'data-regle="commun"')
        self.assertContains(reponse, 'data-regle="different"')
        self.assertContains(reponse, 'data-regle="confirmation"')
        self.assertContains(reponse, 'aria-live="polite"')
        self.assertContains(reponse, "data-resume")
        self.assertContains(reponse, "data-jauge")

    def test_page_charge_le_script_avec_defer(self):
        reponse = self._client_connecte().get("/comptes/mot-de-passe/")
        self.assertContains(reponse, "js/mot-de-passe.js")
        self.assertContains(reponse, "defer")

    def test_boutons_afficher_masquer_accessibles(self):
        reponse = self._client_connecte().get("/comptes/mot-de-passe/")
        self.assertContains(reponse, "data-basculer")
        self.assertContains(reponse, 'aria-pressed="false"')

    def test_infos_personnelles_fournies_en_donnees(self):
        reponse = self._client_connecte().get("/comptes/mot-de-passe/")
        self.assertContains(reponse, 'data-username="jdupont"')
        self.assertContains(reponse, 'data-prenom="Jeanne"')
        self.assertContains(reponse, 'data-nom="Dupont"')

    def test_serveur_reste_arbitre_mot_de_passe_trop_court(self):
        reponse = self._client_connecte().post("/comptes/mot-de-passe/", {
            "old_password": "Secret123!",
            "new_password1": "abc",
            "new_password2": "abc",
        })
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "trop court")
        self.assertContains(reponse, "data-checklist")

    def test_mot_de_passe_7_caracteres_refuse_8_caracteres_exige(self):
        reponse = self._client_connecte().post("/comptes/mot-de-passe/", {
            "old_password": "Secret123!",
            "new_password1": "Jz8!kq2",
            "new_password2": "Jz8!kq2",
        })
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "au minimum 8 caract")

    def test_mot_de_passe_8_caracteres_valide_accepte(self):
        from accounts.models import Compte
        compte = Compte.objects.create_user(username="courte", password="Secret123!")
        compte.force_password_change = False
        compte.save()
        client = Client()
        client.force_login(compte)
        reponse = client.post("/comptes/mot-de-passe/", {
            "old_password": "Secret123!",
            "new_password1": "Jz8!kq2m",
            "new_password2": "Jz8!kq2m",
        })
        self.assertEqual(reponse.status_code, 302)
        compte.refresh_from_db()
        self.assertTrue(compte.check_password("Jz8!kq2m"))

    def test_page_mot_de_passe_non_mise_en_cache(self):
        reponse = self._client_connecte().get("/comptes/mot-de-passe/")
        self.assertEqual(reponse.status_code, 200)
        self.assertIn("no-store", reponse["Cache-Control"])

    def test_referrer_policy_same_origin(self):
        reponse = self._client_connecte().get("/comptes/mot-de-passe/")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.headers.get("Referrer-Policy"), "same-origin")

    def test_reglage_email_utilise_les_cles_django(self):
        from django.conf import settings
        self.assertTrue(hasattr(settings, "EMAIL_BACKEND"))
        self.assertFalse(hasattr(settings, "MAILERS"))


class CompteAdminTest(TestCase):
    def test_compte_enregistre_dans_ladmin(self):
        from accounts.models import Compte
        self.assertIn(Compte, admin.site._registry)

    def test_admin_compte_permet_de_choisir_la_localisation(self):
        from accounts.models import Compte
        from catalogue.models import Site

        site = Site.objects.create(legacy_idlocation=5, libelle="Médiathèque test")
        admin_user = Compte.objects.create_superuser(
            username="admin-localisation", password="Admin-Secret123!"
        )
        admin_user.force_password_change = False
        admin_user.save(update_fields=["force_password_change"])
        cible = Compte.objects.create_user(username="jdupont")
        client = Client()
        client.force_login(admin_user)
        reponse = client.get(
            reverse("admin:accounts_compte_change", args=[cible.pk])
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, 'name="site"')
        self.assertContains(reponse, site.libelle)

    def test_admin_modification_site_marque_localisation_manuelle(self):
        from types import SimpleNamespace

        from django.test import RequestFactory

        from accounts.models import Compte
        from catalogue.models import Site

        site = Site.objects.create(legacy_idlocation=5, libelle="Médiathèque test")
        admin_user = Compte.objects.create_superuser(
            username="admin-localisation", password="Admin-Secret123!"
        )
        admin_modele = admin.site._registry[Compte]
        request = RequestFactory().post("/admin/accounts/compte/")
        request.user = admin_user

        cible = Compte.objects.create_user(username="jdupont", site=site)
        admin_modele.save_model(
            request, cible, SimpleNamespace(changed_data=["site"]), change=True
        )
        cible.refresh_from_db()
        self.assertEqual(cible.site, site)
        self.assertTrue(cible.site_defini_manuellement)

        autre = Compte.objects.create_user(username="jautre", site=site)
        admin_modele.save_model(
            request, autre, SimpleNamespace(changed_data=[]), change=True
        )
        autre.refresh_from_db()
        self.assertFalse(autre.site_defini_manuellement)

    def test_reinitialisation_admin_force_le_changement(self):
        from accounts.models import Compte
        admin_user = Compte.objects.create_superuser(
            username="admin", password="Admin-Secret123!"
        )
        admin_user.force_password_change = False
        admin_user.save(update_fields=["force_password_change"])
        cible = Compte.objects.create_user(username="jdupont", password="Secret123!")
        cible.force_password_change = False
        cible.save(update_fields=["force_password_change"])

        client = Client()
        client.force_login(admin_user)
        url = reverse("admin:auth_user_password_change", args=[cible.pk])
        reponse = client.post(url, {
            "password1": "Nouveau-Secret456!",
            "password2": "Nouveau-Secret456!",
            "usable_password": "true",
        })

        self.assertEqual(reponse.status_code, 302)
        cible.refresh_from_db()
        self.assertTrue(cible.force_password_change)
        self.assertTrue(cible.check_password("Nouveau-Secret456!"))
