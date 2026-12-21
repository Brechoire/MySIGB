"""Tests de l'import des adhérents PMB (dump synthétique, aucune donnée réelle)."""
import io
import json
import tempfile
from datetime import UTC, date, datetime
from pathlib import Path

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from adherents.management.commands.import_pmb_adherents import extraire
from adherents.models import (
    AccesOpac,
    Adherent,
    AdhesionGroupe,
    CategorieAdherent,
    CodeStatAdherent,
    GroupeAdherent,
    StatutAdherent,
)
from catalogue.models import Site

DUMP = """-- MariaDB dump fictif
CREATE TABLE `empr_categ` (
  `id_categ_empr` smallint(5) unsigned NOT NULL AUTO_INCREMENT,
  `libelle` varchar(255) NOT NULL DEFAULT '',
  `duree_adhesion` int(10) unsigned DEFAULT 365,
  `age_min` int(3) unsigned NOT NULL DEFAULT 0,
  `age_max` int(3) unsigned NOT NULL DEFAULT 0,
  PRIMARY KEY (`id_categ_empr`)
) ENGINE=MyISAM;
INSERT INTO `empr_categ` VALUES (1,'Adulte',365,18,0),(2,'Enfant',365,0,17);
CREATE TABLE `empr_codestat` (
  `idcode` smallint(5) unsigned NOT NULL AUTO_INCREMENT,
  `libelle` varchar(255) NOT NULL DEFAULT 'DEFAULT',
  PRIMARY KEY (`idcode`)
) ENGINE=MyISAM;
INSERT INTO `empr_codestat` VALUES (2,'Commune'),(3,'Hors CC');
CREATE TABLE `empr_statut` (
  `idstatut` smallint(5) unsigned NOT NULL AUTO_INCREMENT,
  `statut_libelle` varchar(255) NOT NULL DEFAULT '',
  `allow_loan` tinyint(4) NOT NULL DEFAULT 1,
  PRIMARY KEY (`idstatut`)
) ENGINE=MyISAM;
INSERT INTO `empr_statut` VALUES (1,'Actif',1),(2,'Interdit',0);
CREATE TABLE `groupe` (
  `id_groupe` int(6) unsigned NOT NULL AUTO_INCREMENT,
  `libelle_groupe` varchar(255) NOT NULL,
  PRIMARY KEY (`id_groupe`)
) ENGINE=MyISAM;
INSERT INTO `groupe` VALUES (3,'Famille A'),(4,'Collectivite B');
CREATE TABLE `empr` (
  `id_empr` int(10) unsigned NOT NULL AUTO_INCREMENT,
  `empr_cb` varchar(255) DEFAULT NULL,
  `empr_nom` varchar(255) NOT NULL DEFAULT '',
  `empr_prenom` varchar(255) NOT NULL DEFAULT '',
  `empr_adr1` varchar(255) NOT NULL DEFAULT '',
  `empr_adr2` varchar(255) NOT NULL DEFAULT '',
  `empr_cp` varchar(10) NOT NULL DEFAULT '',
  `empr_ville` varchar(255) NOT NULL DEFAULT '',
  `empr_pays` varchar(255) NOT NULL DEFAULT '',
  `empr_mail` varchar(255) NOT NULL DEFAULT '',
  `empr_tel1` varchar(255) NOT NULL DEFAULT '',
  `empr_tel2` varchar(255) NOT NULL DEFAULT '',
  `empr_prof` varchar(255) NOT NULL DEFAULT '',
  `empr_year` int(4) unsigned NOT NULL DEFAULT 0,
  `empr_categ` smallint(5) unsigned NOT NULL DEFAULT 0,
  `empr_codestat` smallint(5) unsigned NOT NULL DEFAULT 0,
  `empr_creation` datetime NOT NULL DEFAULT '0000-00-00 00:00:00',
  `empr_modif` date NOT NULL DEFAULT '0000-00-00',
  `empr_sexe` tinyint(3) unsigned NOT NULL DEFAULT 0,
  `empr_login` varchar(255) NOT NULL DEFAULT '',
  `empr_password` varchar(255) NOT NULL DEFAULT '',
  `empr_password_is_encrypted` int(1) NOT NULL DEFAULT 0,
  `empr_digest` varchar(255) NOT NULL DEFAULT '',
  `empr_date_adhesion` date DEFAULT NULL,
  `empr_date_expiration` date DEFAULT NULL,
  `empr_msg` text DEFAULT NULL,
  `empr_lang` varchar(10) NOT NULL DEFAULT 'fr_FR',
  `empr_ldap` tinyint(1) unsigned DEFAULT 0,
  `last_loan_date` date DEFAULT NULL,
  `empr_location` int(6) unsigned NOT NULL DEFAULT 1,
  `date_fin_blocage` date NOT NULL DEFAULT '0000-00-00',
  `total_loans` bigint(20) unsigned NOT NULL DEFAULT 0,
  `empr_statut` bigint(20) unsigned NOT NULL DEFAULT 1,
  `cle_validation` varchar(255) NOT NULL DEFAULT '',
  `empr_pnb_password` varchar(255) NOT NULL DEFAULT '',
  `mfa_secret_code` varchar(255) DEFAULT NULL,
  PRIMARY KEY (`id_empr`)
) ENGINE=MyISAM;
INSERT INTO `empr` VALUES
(10,'CB0001','Dupont','Marie','12 rue des Lilas','Appt 4','59100','Roubaix','France','marie.dupont@example.test','0611223344','','Enseignante',1985,1,2,'2024-01-15 10:30:00','2024-02-01',2,'mdupont','secret-hash','1','digest-secret','2024-01-15','2026-01-15','RAS','fr_FR',0,'2025-06-01',5,'2025-12-31',12,1,'cle-validation-secrete','pnb-secret','mfa-secret'),
(11,'CB0002','Martin','Paul','','','','Lille','','paul.martin@example.test','','','',0,99,99,'0000-00-00 00:00:00','0000-00-00',0,'pmartin','','0','',NULL,NULL,'','en_GB',0,NULL,5,'0000-00-00',3,99,'','','');
CREATE TABLE `empr_groupe` (
  `empr_id` int(6) unsigned NOT NULL DEFAULT 0,
  `groupe_id` int(6) unsigned NOT NULL DEFAULT 0,
  PRIMARY KEY (`empr_id`,`groupe_id`)
) ENGINE=MyISAM;
INSERT INTO `empr_groupe` VALUES (10,3),(10,4),(11,99),(99,3);
"""

INTERDITS = (
    "secret-hash",
    "digest-secret",
    "cle-validation-secrete",
    "pnb-secret",
    "mfa-secret",
)


def _dump(contenu: str = DUMP) -> Path:
    dossier = Path(tempfile.mkdtemp())
    chemin = dossier / "adherents_fictif.sql"
    chemin.write_text(contenu, encoding="utf-8")
    return chemin


class ImportAdherentsCommandeTest(TestCase):
    def setUp(self):
        self.site = Site.objects.create(
            legacy_idlocation=5, libelle="Médiathèque Antoon Krings"
        )

    def _commande(self, *options, dump=None):
        sortie = io.StringIO()
        call_command(
            "import_pmb_adherents",
            f"--source={dump or _dump()}",
            *options,
            stdout=sortie,
        )
        return sortie.getvalue()

    def test_commande_existe(self):
        self.assertTrue(self._commande())

    def test_groupe_zero_ne_signale_pas_une_reference_absente(self):
        sortie = self._commande("--apply", dump=_dump(DUMP.replace("(11,99)", "(11,0)")))
        self.assertIn("sans_groupe=1", sortie)
        self.assertIn("references_manquantes=4", sortie)

    def test_complements_et_reimport(self):
        source = DUMP + """
CREATE TABLE `empr_custom` (
  `idchamp` int,
  `name` varchar(255)
);
INSERT INTO `empr_custom` VALUES (7,'cp_ancien_num'),(8,'cp_date_naissance'),(9,'cp_lieu_naissance'),(10,'departement_naissance'),(11,'cp_mailing'),(12,'cp_portage_dom');
CREATE TABLE `empr_custom_values` (
  `empr_custom_champ` int,
  `empr_custom_origine` int,
  `empr_custom_small_text` varchar(255),
  `empr_custom_integer` int
);
INSERT INTO `empr_custom_values` VALUES (7,10,'00102',NULL),(8,10,'12.04.85',NULL),(9,10,'Roubaix',NULL),(10,10,'02',NULL),(11,10,NULL,2),(12,10,'oui',NULL),(8,11,'2000',NULL);
"""
        dump = _dump(source)
        sortie = self._commande("--apply", dump=dump)
        self.assertIn("naissance_incomplete_ou_invalide", sortie)
        lecteur = Adherent.objects.get(legacy_empr_id=10)
        self.assertEqual(lecteur.date_naissance, date(1985, 4, 12))
        self.assertEqual(lecteur.lieu_naissance, "Roubaix")
        self.assertEqual(lecteur.departement_naissance, "02")
        self.assertEqual(lecteur.ancien_numero, "00102")
        self.assertIs(lecteur.mailing_animations, False)
        self.assertIs(lecteur.portage_domicile, True)
        self.assertIsNone(Adherent.objects.get(legacy_empr_id=11).mailing_animations)
        acces = AccesOpac.objects.create(adherent=lecteur, mot_de_passe="!inutilisable")
        self._commande("--apply", "--limite=1", dump=dump)
        acces.refresh_from_db()
        self.assertEqual(acces.mot_de_passe, "!inutilisable")
        self.assertEqual(lecteur.groupes.count(), 2)

    def test_identifiant_et_site_indispensables(self):
        for source in (DUMP.replace("pmartin", ""), DUMP.replace("pmartin", "MDUPONT"),
                       DUMP.replace("NULL,5,'0000", "NULL,404,'0000")):
            with self.assertRaises(CommandError):
                self._commande("--apply", dump=_dump(source))
        self.assertFalse(Adherent.objects.exists())

    def test_dry_run_par_defaut_n_ecrit_rien(self):
        sortie = self._commande()
        self.assertIn("mode=dry-run : aucune ecriture", sortie)
        self.assertEqual(Adherent.objects.count(), 0)
        self.assertEqual(CategorieAdherent.objects.count(), 0)
        self.assertEqual(AdhesionGroupe.objects.count(), 0)

    def test_apply_importe_referentiels_et_adherents(self):
        self._commande("--apply")
        self.assertEqual(CategorieAdherent.objects.count(), 2)
        self.assertEqual(CodeStatAdherent.objects.count(), 2)
        self.assertEqual(StatutAdherent.objects.count(), 2)
        self.assertEqual(GroupeAdherent.objects.count(), 2)
        self.assertEqual(Adherent.objects.count(), 2)
        self.assertEqual(AdhesionGroupe.objects.count(), 2)

    def test_valeurs_et_relations(self):
        self._commande("--apply")
        adherent = Adherent.objects.get(legacy_empr_id=10)
        self.assertEqual(adherent.code_barres, "CB0001")
        self.assertEqual(adherent.identifiant_opac, "mdupont")
        self.assertEqual(adherent.nom, "Dupont")
        self.assertEqual(adherent.prenom, "Marie")
        self.assertEqual(adherent.nom_complet, "Marie Dupont")
        self.assertEqual(adherent.adresse1, "12 rue des Lilas")
        self.assertEqual(adherent.adresse2, "Appt 4")
        self.assertEqual(adherent.code_postal, "59100")
        self.assertEqual(adherent.ville, "Roubaix")
        self.assertEqual(adherent.pays, "France")
        self.assertEqual(adherent.mail, "marie.dupont@example.test")
        self.assertEqual(adherent.tel1, "0611223344")
        self.assertEqual(adherent.profession, "Enseignante")
        self.assertEqual(adherent.annee_naissance, 1985)
        self.assertEqual(adherent.sexe, 2)
        self.assertEqual(adherent.categorie.libelle, "Adulte")
        self.assertEqual(adherent.code_stat.libelle, "Commune")
        self.assertEqual(adherent.statut.libelle, "Actif")
        self.assertTrue(adherent.statut.allow_loan)
        self.assertEqual(adherent.site, self.site)
        self.assertEqual(adherent.date_adhesion, date(2024, 1, 15))
        self.assertEqual(adherent.date_expiration, date(2026, 1, 15))
        self.assertEqual(adherent.date_fin_blocage, date(2025, 12, 31))
        self.assertEqual(
            adherent.date_creation, datetime(2024, 1, 15, 10, 30, tzinfo=UTC)
        )
        self.assertEqual(adherent.date_modification, date(2024, 2, 1))
        self.assertEqual(adherent.dernier_pret, date(2025, 6, 1))
        self.assertEqual(adherent.total_prets, 12)
        self.assertEqual(adherent.message, "RAS")
        self.assertEqual(adherent.langue, "fr")
        self.assertEqual(
            {groupe.libelle for groupe in adherent.groupes.all()},
            {"Famille A", "Collectivite B"},
        )

    def test_valeurs_absentes_et_references_inconnues(self):
        sortie = self._commande("--apply")
        adherent = Adherent.objects.get(legacy_empr_id=11)
        self.assertIsNone(adherent.categorie)
        self.assertIsNone(adherent.code_stat)
        self.assertIsNone(adherent.statut)
        self.assertEqual(adherent.site, self.site)
        self.assertIsNone(adherent.annee_naissance)
        self.assertIsNone(adherent.date_creation)
        self.assertIsNone(adherent.date_modification)
        self.assertIsNone(adherent.date_adhesion)
        self.assertIsNone(adherent.date_expiration)
        self.assertIsNone(adherent.date_fin_blocage)
        self.assertIsNone(adherent.dernier_pret)
        self.assertEqual(adherent.langue, "en")
        self.assertEqual(adherent.total_prets, 3)
        self.assertIn("references_manquantes=5", sortie)
        self.assertIn("detail={'empr': 3, 'empr_groupe': 2}", sortie)
        self.assertEqual(adherent.groupes.count(), 0)
        self.assertFalse(
            StatutAdherent.objects.get(legacy_idstatut=2).allow_loan
        )

    def test_secrets_jamais_extraits(self):
        interdits = {
            "empr_password",
            "empr_password_is_encrypted",
            "empr_digest",
            "cle_validation",
            "empr_pnb_password",
            "empr_pnb_password_hint",
            "mfa_secret_code",
            "mfa_favorite",
            "empr_ldap",
        }
        noms_champs = {champ.name for champ in Adherent._meta.get_fields()}
        self.assertFalse(noms_champs & interdits)

        dossier = Path(tempfile.mkdtemp())
        extraire(_dump(), dossier)
        contenu = (dossier / "empr.jsonl").read_text(encoding="utf-8")
        lignes = [json.loads(ligne) for ligne in contenu.splitlines()]
        self.assertEqual(len(lignes), 2)
        for ligne in lignes:
            self.assertFalse(set(ligne) & interdits)
        for valeur in INTERDITS:
            self.assertNotIn(valeur, contenu)

    def test_sortie_et_rejets_sans_donnee_personnelle(self):
        dump = _dump(DUMP + "INSERT INTO `empr` VALUES (12,'CB0003');\n")
        rejets = Path(tempfile.mkdtemp()) / "rejets.json"
        sortie = self._commande("--apply", f"--rejets={rejets}", dump=dump)
        for valeur in (
            "Dupont",
            "Marie",
            "marie.dupont@example.test",
            "CB0001",
            "CB0003",
            "mdupont",
            *INTERDITS,
        ):
            self.assertNotIn(valeur, sortie)
        contenu = rejets.read_text(encoding="utf-8")
        self.assertNotIn("CB0003", contenu)
        self.assertEqual(
            json.loads(contenu)[0]["motif"], "nombre de colonnes inattendu"
        )

    def test_apply_est_idempotent(self):
        self._commande("--apply")
        sortie = self._commande("--apply")
        self.assertEqual(Adherent.objects.count(), 2)
        self.assertEqual(AdhesionGroupe.objects.count(), 2)
        self.assertIn(
            "empr: lus=2 crees=0 existants=2 mis_a_jour=2 rejets=0", sortie
        )
        self.assertIn(
            "empr_groupe: lus=4 crees=0 existants=2 mis_a_jour=0 rejets=0",
            sortie,
        )

    def test_reexecution_actualise_les_adherents(self):
        self._commande("--apply")
        dump = _dump(DUMP.replace("'Dupont'", "'Durand'"))
        self._commande("--apply", dump=dump)
        self.assertEqual(Adherent.objects.get(legacy_empr_id=10).nom, "Durand")
        self.assertEqual(Adherent.objects.count(), 2)

    def test_reexecution_retire_les_adhesions_obsoletes(self):
        self._commande("--apply")
        dump = _dump(
            DUMP.replace(
                "INSERT INTO `empr_groupe` VALUES (10,3),(10,4),(11,99),(99,3);",
                "INSERT INTO `empr_groupe` VALUES (10,3);",
            )
        )
        sortie = self._commande("--apply", dump=dump)
        self.assertEqual(AdhesionGroupe.objects.count(), 1)
        self.assertIn(
            "empr_groupe: lus=1 crees=0 existants=1 mis_a_jour=0 rejets=0",
            sortie,
        )

    def test_limite_borne_les_lignes(self):
        self._commande("--apply", "--limite=1")
        self.assertEqual(Adherent.objects.count(), 1)
        self.assertEqual(CategorieAdherent.objects.count(), 1)
        self.assertEqual(AdhesionGroupe.objects.count(), 1)

    def test_source_introuvable(self):
        with self.assertRaises(CommandError):
            self._commande(dump=Path(tempfile.mkdtemp()) / "absent.sql")
