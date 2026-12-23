"""Tests de l'import du catalogue PMB (dump synthétique, aucune donnée réelle)."""
import base64
import io
import tempfile
from pathlib import Path

from django.core.management import call_command
from django.test import TestCase

from catalogue.management.commands.import_pmb_catalogue import Chargeur
from catalogue.models import (
    Auteur,
    Bulletin,
    Categorie,
    CodeStat,
    Collection,
    Editeur,
    Exemplaire,
    Notice,
    NoticeCategorie,
    Responsabilite,
    Section,
    Serie,
    Site,
    SousCollection,
    StatutExemplaire,
    TypeDocument,
)

DUMP = """-- MariaDB dump fictif
CREATE TABLE `docs_location` (
  `idlocation` smallint(5) unsigned NOT NULL AUTO_INCREMENT,
  `location_libelle` varchar(255) DEFAULT NULL,
  `location_visible_opac` tinyint(1) NOT NULL DEFAULT 1,
  PRIMARY KEY (`idlocation`)
) ENGINE=MyISAM;
INSERT INTO `docs_location` VALUES (5,'Médiathèque Antoon Krings',1);
CREATE TABLE `docs_section` (
  `idsection` smallint(5) unsigned NOT NULL AUTO_INCREMENT,
  `section_libelle` varchar(255) DEFAULT NULL,
  `section_libelle_opac` varchar(255) NOT NULL DEFAULT '',
  PRIMARY KEY (`idsection`)
) ENGINE=MyISAM;
INSERT INTO `docs_section` VALUES (1,'Fiction adulte','');
CREATE TABLE `docs_statut` (
  `idstatut` smallint(5) unsigned NOT NULL AUTO_INCREMENT,
  `statut_libelle` varchar(255) DEFAULT NULL,
  `statut_libelle_opac` varchar(255) NOT NULL DEFAULT '',
  `pret_flag` tinyint(4) NOT NULL DEFAULT 1,
  `transfert_flag` tinyint(4) unsigned NOT NULL DEFAULT 1,
  `statut_allow_resa` int(1) unsigned NOT NULL DEFAULT 0,
  PRIMARY KEY (`idstatut`)
) ENGINE=MyISAM;
INSERT INTO `docs_statut` VALUES (1,'Empruntable','',1,1,1);
CREATE TABLE `docs_type` (
  `idtyp_doc` int(5) unsigned NOT NULL AUTO_INCREMENT,
  `tdoc_libelle` varchar(255) DEFAULT NULL,
  `duree_pret` smallint(6) NOT NULL DEFAULT 31,
  `duree_resa` int(6) unsigned NOT NULL DEFAULT 15,
  `tarif_pret` decimal(16,2) NOT NULL DEFAULT 0.00,
  `tdoc_codage_import` varchar(255) NOT NULL DEFAULT '',
  PRIMARY KEY (`idtyp_doc`)
) ENGINE=MyISAM;
INSERT INTO `docs_type` VALUES (42,'Livre',31,15,0.00,'');
CREATE TABLE `docs_codestat` (
  `idcode` smallint(5) unsigned NOT NULL AUTO_INCREMENT,
  `codestat_libelle` varchar(255) DEFAULT NULL,
  PRIMARY KEY (`idcode`)
) ENGINE=MyISAM;
INSERT INTO `docs_codestat` VALUES (14,'Adulte');
CREATE TABLE `publishers` (
  `ed_id` mediumint(8) unsigned NOT NULL AUTO_INCREMENT,
  `ed_name` varchar(255) NOT NULL DEFAULT '',
  `ed_web` varchar(255) NOT NULL DEFAULT '',
  `ed_comment` text DEFAULT NULL,
  PRIMARY KEY (`ed_id`)
) ENGINE=MyISAM;
INSERT INTO `publishers` VALUES (1,'Gallimard','',''),(10,'Editeur X','','');
CREATE TABLE `collections` (
  `collection_id` mediumint(8) unsigned NOT NULL AUTO_INCREMENT,
  `collection_name` varchar(255) NOT NULL DEFAULT '',
  `collection_parent` mediumint(8) unsigned NOT NULL DEFAULT 0,
  `collection_issn` varchar(12) NOT NULL DEFAULT '',
  `collection_web` text NOT NULL,
  `collection_comment` text NOT NULL,
  PRIMARY KEY (`collection_id`)
) ENGINE=MyISAM;
INSERT INTO `collections` VALUES (10,'Folio',10,'','',''),(11,'Série X',10,'','','');
CREATE TABLE `sub_collections` (
  `sub_coll_id` mediumint(8) unsigned NOT NULL AUTO_INCREMENT,
  `sub_coll_name` varchar(255) NOT NULL DEFAULT '',
  `sub_coll_parent` mediumint(9) unsigned NOT NULL DEFAULT 0,
  `sub_coll_issn` varchar(12) NOT NULL DEFAULT '',
  `subcollection_web` text NOT NULL,
  `subcollection_comment` text NOT NULL,
  PRIMARY KEY (`sub_coll_id`)
) ENGINE=MyISAM;
INSERT INTO `sub_collections` VALUES (20,'Poche',10,'','','');
CREATE TABLE `series` (
  `serie_id` mediumint(8) unsigned NOT NULL AUTO_INCREMENT,
  `serie_name` varchar(255) NOT NULL DEFAULT '',
  PRIMARY KEY (`serie_id`)
) ENGINE=MyISAM;
INSERT INTO `series` VALUES (500,'Autre série'),(1000,'Ma série');
CREATE TABLE `categories` (
  `num_thesaurus` int(3) unsigned NOT NULL DEFAULT 1,
  `num_noeud` int(9) unsigned NOT NULL DEFAULT 0,
  `langue` varchar(5) NOT NULL DEFAULT 'fr_FR',
  `libelle_categorie` text NOT NULL,
  PRIMARY KEY (`num_noeud`,`langue`)
) ENGINE=MyISAM;
INSERT INTO `categories` VALUES (1,100,'fr_FR','Roman');
CREATE TABLE `authors` (
  `author_id` mediumint(8) unsigned NOT NULL AUTO_INCREMENT,
  `author_type` enum('70','71','72') NOT NULL DEFAULT '70',
  `author_name` varchar(255) NOT NULL DEFAULT '',
  `author_rejete` varchar(255) NOT NULL DEFAULT '',
  `author_date` varchar(255) NOT NULL DEFAULT '',
  `author_see` mediumint(8) unsigned NOT NULL DEFAULT 0,
  `author_web` varchar(255) NOT NULL DEFAULT '',
  `author_comment` text DEFAULT NULL,
  `author_lieu` varchar(255) NOT NULL DEFAULT '',
  `author_ville` varchar(255) NOT NULL DEFAULT '',
  `author_pays` varchar(255) NOT NULL DEFAULT '',
  `author_subdivision` varchar(255) NOT NULL DEFAULT '',
  `author_numero` varchar(50) NOT NULL DEFAULT '',
  `author_isni` varchar(255) NOT NULL DEFAULT '',
  PRIMARY KEY (`author_id`)
) ENGINE=MyISAM;
INSERT INTO `authors` VALUES (1,'70','Hugo, Victor','','1802-1885',0,'','','','','','','',''),(2,'70','Renvoi','','',1,'','','','','','','','');
CREATE TABLE `notices` (
  `notice_id` mediumint(8) unsigned NOT NULL AUTO_INCREMENT,
  `typdoc` char(2) NOT NULL DEFAULT 'a',
  `tit1` text DEFAULT NULL,
  `tit2` text DEFAULT NULL,
  `tit3` text DEFAULT NULL,
  `tit4` text DEFAULT NULL,
  `tparent_id` mediumint(8) unsigned NOT NULL DEFAULT 0,
  `tnvol` varchar(100) NOT NULL DEFAULT '',
  `ed1_id` mediumint(8) unsigned NOT NULL DEFAULT 0,
  `ed2_id` mediumint(8) unsigned NOT NULL DEFAULT 0,
  `coll_id` mediumint(8) unsigned NOT NULL DEFAULT 0,
  `subcoll_id` mediumint(8) unsigned NOT NULL DEFAULT 0,
  `year` varchar(50) DEFAULT NULL,
  `nocoll` varchar(255) DEFAULT NULL,
  `mention_edition` varchar(255) NOT NULL DEFAULT '',
  `code` varchar(50) NOT NULL DEFAULT '',
  `npages` varchar(255) DEFAULT NULL,
  `ill` varchar(255) DEFAULT NULL,
  `size` varchar(255) DEFAULT NULL,
  `accomp` varchar(255) DEFAULT NULL,
  `n_gen` text NOT NULL,
  `n_contenu` text NOT NULL,
  `n_resume` text NOT NULL,
  `lien` text NOT NULL,
  `eformat` varchar(255) NOT NULL DEFAULT '',
  `niveau_biblio` char(1) NOT NULL DEFAULT 'm',
  `niveau_hierar` char(1) NOT NULL DEFAULT '0',
  `statut` int(5) NOT NULL DEFAULT 1,
  `commentaire_gestion` text NOT NULL,
  `prix` varchar(255) NOT NULL DEFAULT '',
  `create_date` datetime NOT NULL DEFAULT '2005-01-01 00:00:00',
  `update_date` timestamp NOT NULL DEFAULT current_timestamp() ON UPDATE current_timestamp(),
  `signature` varchar(255) NOT NULL DEFAULT '',
  `thumbnail_url` mediumblob NOT NULL,
  `date_parution` date NOT NULL DEFAULT '0000-00-00',
  `indexation_lang` varchar(20) NOT NULL DEFAULT '',
  PRIMARY KEY (`notice_id`)
) ENGINE=MyISAM;
INSERT INTO `notices` VALUES (1000,'a','Les Misérables','roman','','',0,'',1,0,10,20,'1862','','','978-2-1234','600','','','','','','','','', 'm','0',1,'','19.90','2020-01-15 10:00:00','2021-02-01 12:00:00','','https://exemple.test/couverture-1000.webp','0000-00-00','fr'),(1001,'a','Suite','','','',1000,'',999,0,0,0,'1900','','','','','','','','','','','','','m','1',1,'','','2020-01-16 10:00:00','2021-02-02 12:00:00','','','1900-01-01','');
CREATE TABLE `bulletins` (
  `bulletin_id` int(8) unsigned NOT NULL AUTO_INCREMENT,
  `bulletin_numero` varchar(255) NOT NULL DEFAULT '',
  `bulletin_notice` int(8) NOT NULL DEFAULT 0,
  `mention_date` varchar(255) NOT NULL DEFAULT '',
  `date_date` date NOT NULL DEFAULT '0000-00-00',
  `bulletin_titre` text DEFAULT NULL,
  `bulletin_cb` varchar(30) DEFAULT NULL,
  `num_notice` int(10) unsigned NOT NULL DEFAULT 0,
  PRIMARY KEY (`bulletin_id`)
) ENGINE=MyISAM;
INSERT INTO `bulletins` VALUES (2000,'2024-01',1000,'janvier','2024-01-15','Bulletin de janvier','B0001',1001),(2001,'2024-02',1000,'février','2024-02-15','Bulletin de février','B0001',1001);
CREATE TABLE `exemplaires` (
  `expl_id` int(10) unsigned NOT NULL AUTO_INCREMENT,
  `expl_cb` varchar(255) DEFAULT NULL,
  `expl_notice` int(10) unsigned NOT NULL DEFAULT 0,
  `expl_bulletin` int(10) unsigned NOT NULL DEFAULT 0,
  `expl_typdoc` int(5) unsigned NOT NULL DEFAULT 0,
  `expl_cote` varchar(255) DEFAULT NULL,
  `expl_section` smallint(5) unsigned NOT NULL DEFAULT 0,
  `expl_statut` smallint(5) unsigned NOT NULL DEFAULT 0,
  `expl_location` smallint(5) unsigned NOT NULL DEFAULT 0,
  `expl_codestat` smallint(5) unsigned NOT NULL DEFAULT 0,
  `expl_date_depot` date NOT NULL DEFAULT '0000-00-00',
  `expl_date_retour` date NOT NULL DEFAULT '0000-00-00',
  `expl_note` tinytext NOT NULL,
  `expl_prix` varchar(255) NOT NULL DEFAULT '',
  `expl_lastempr` int(10) unsigned NOT NULL DEFAULT 0,
  `last_loan_date` date DEFAULT NULL,
  `create_date` datetime NOT NULL DEFAULT '2005-01-01 00:00:00',
  `update_date` timestamp NOT NULL DEFAULT current_timestamp() ON UPDATE current_timestamp(),
  `expl_comment` text DEFAULT NULL,
  `expl_nbparts` int(8) unsigned NOT NULL DEFAULT 1,
  PRIMARY KEY (`expl_id`),
  UNIQUE KEY `cb` (`expl_cb`)
) ENGINE=MyISAM;
INSERT INTO `exemplaires` VALUES (3000,'000123',1000,0,42,'R HUGO',1,1,5,14,'0000-00-00','0000-00-00','','',0,NULL,'2020-01-15 10:00:00','2021-02-01 12:00:00','',1),(3001,NULL,0,2000,42,'P REVUE',1,1,5,14,'0000-00-00','0000-00-00','','',0,NULL,'2020-01-15 10:00:00','2021-02-01 12:00:00','',1);
CREATE TABLE `responsability` (
  `id_responsability` int(10) unsigned NOT NULL AUTO_INCREMENT,
  `responsability_author` mediumint(8) unsigned NOT NULL DEFAULT 0,
  `responsability_notice` mediumint(8) unsigned NOT NULL DEFAULT 0,
  `responsability_fonction` varchar(4) NOT NULL DEFAULT '',
  `responsability_type` mediumint(1) unsigned NOT NULL DEFAULT 0,
  `responsability_ordre` smallint(2) unsigned NOT NULL DEFAULT 0,
  PRIMARY KEY (`id_responsability`,`responsability_author`,`responsability_notice`,`responsability_fonction`)
) ENGINE=MyISAM;
INSERT INTO `responsability` VALUES (1,1,1000,'070',0,1),(2,1,1000,'070',0,1);
CREATE TABLE `notices_categories` (
  `notcateg_notice` int(9) unsigned NOT NULL DEFAULT 0,
  `num_noeud` int(9) unsigned NOT NULL DEFAULT 0,
  `num_vedette` int(3) unsigned NOT NULL DEFAULT 0,
  `ordre_vedette` int(3) unsigned NOT NULL DEFAULT 1,
  `ordre_categorie` smallint(2) unsigned NOT NULL DEFAULT 0,
  PRIMARY KEY (`notcateg_notice`,`num_noeud`,`num_vedette`)
) ENGINE=MyISAM;
INSERT INTO `notices_categories` VALUES (1000,100,1,1,0);
"""


PNG_1X1 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk"
    "+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


def _dump() -> Path:
    dossier = Path(tempfile.mkdtemp())
    chemin = dossier / "catalogue_fictif.sql"
    chemin.write_text(DUMP, encoding="utf-8")
    return chemin


class ImportCatalogueCommandeTest(TestCase):
    def _commande(self, *options):
        sortie = io.StringIO()
        call_command("import_pmb_catalogue", f"--source={_dump()}", *options, stdout=sortie)
        return sortie.getvalue()

    def test_commande_existe(self):
        self.assertTrue(self._commande())

    def test_dry_run_par_defaut_n_ecrit_rien(self):
        sortie = self._commande()
        self.assertIn("notices", sortie)
        self.assertEqual(Notice.objects.count(), 0)
        self.assertEqual(Exemplaire.objects.count(), 0)

    def test_apply_importe_toutes_les_tables(self):
        self._commande("--apply")
        self.assertEqual(Site.objects.count(), 1)
        self.assertEqual(Section.objects.count(), 1)
        self.assertEqual(StatutExemplaire.objects.count(), 1)
        self.assertEqual(TypeDocument.objects.count(), 1)
        self.assertEqual(CodeStat.objects.count(), 1)
        self.assertEqual(Editeur.objects.count(), 2)
        self.assertEqual(Collection.objects.count(), 2)
        self.assertEqual(Serie.objects.count(), 2)
        self.assertEqual(SousCollection.objects.count(), 1)
        self.assertEqual(Categorie.objects.count(), 1)
        self.assertEqual(Auteur.objects.count(), 2)
        self.assertEqual(Notice.objects.count(), 2)
        self.assertEqual(Bulletin.objects.count(), 2)
        self.assertEqual(Exemplaire.objects.count(), 2)
        self.assertEqual(Responsabilite.objects.count(), 1)
        self.assertEqual(NoticeCategorie.objects.count(), 1)

    def test_couvertures_url_externe_et_vide(self):
        self._commande("--apply")
        notice = Notice.objects.get(legacy_notice_id=1000)
        self.assertEqual(
            notice.couverture_url, "https://exemple.test/couverture-1000.webp"
        )
        self.assertFalse(notice.couverture)
        autre = Notice.objects.get(legacy_notice_id=1001)
        self.assertEqual(autre.couverture_url, "")
        self.assertFalse(autre.couverture)

    def test_relations_et_valeurs(self):
        self._commande("--apply")
        notice = Notice.objects.get(legacy_notice_id=1000)
        self.assertEqual(notice.editeur_1.nom, "Gallimard")
        self.assertEqual(notice.collection.nom, "Folio")
        self.assertEqual(notice.sous_collection.nom, "Poche")
        self.assertIsNone(notice.date_parution)
        serie = Notice.objects.get(legacy_notice_id=1001).serie
        self.assertEqual(serie.legacy_serie_id, 1000)
        self.assertEqual(serie.nom, "Ma série")
        self.assertEqual(
            Collection.objects.get(legacy_collection_id=11).editeur.nom, "Editeur X"
        )
        self.assertEqual(SousCollection.objects.get(legacy_sub_coll_id=20).parent.nom, "Folio")
        self.assertEqual(Auteur.objects.get(legacy_author_id=2).see.nom, "Hugo, Victor")

        exemplaire = Exemplaire.objects.get(legacy_expl_id=3000)
        self.assertEqual(exemplaire.code_barres, "000123")
        self.assertEqual(exemplaire.notice, notice)
        self.assertEqual(exemplaire.site.libelle, "Médiathèque Antoon Krings")
        self.assertEqual(exemplaire.type_document.libelle, "Livre")
        bulletin = Bulletin.objects.get(legacy_bulletin_id=2000)
        self.assertEqual(bulletin.notice, notice)
        self.assertEqual(bulletin.notice_depouillement.titre, "Suite")
        self.assertEqual(Exemplaire.objects.get(legacy_expl_id=3001).bulletin, bulletin)

    def test_doublon_responsabilite_deduplique(self):
        self._commande("--apply")
        self.assertEqual(Responsabilite.objects.count(), 1)

    def test_bulletins_avec_meme_code_barres_conserves(self):
        # PMB n'a pas d'unicité sur bulletins.bulletin_cb : deux bulletins
        # peuvent partager le même code-barres, aucun ne doit être perdu.
        self._commande("--apply")
        self.assertEqual(Bulletin.objects.filter(code_barres="B0001").count(), 2)

    def test_reference_absente_laissee_nulle(self):
        sortie = self._commande("--apply")
        self.assertIsNone(Notice.objects.get(legacy_notice_id=1001).editeur_1)
        self.assertIn("references_manquantes=1", sortie)
        self.assertIn("detail={'notices': 1}", sortie)

    def test_apply_est_idempotent(self):
        self._commande("--apply")
        self._commande("--apply")
        self.assertEqual(Notice.objects.count(), 2)
        self.assertEqual(Exemplaire.objects.count(), 2)
        self.assertEqual(Responsabilite.objects.count(), 1)

    def test_reexecution_actualise_les_notices_existantes(self):
        self._commande("--apply")
        chemin = Path(tempfile.mkdtemp()) / "catalogue_modifie.sql"
        chemin.write_text(
            DUMP.replace("'Les Misérables'", "'Les Misérables actualisés'"),
            encoding="utf-8",
        )
        sortie = io.StringIO()
        call_command("import_pmb_catalogue", f"--source={chemin}", "--apply", stdout=sortie)
        self.assertEqual(Notice.objects.count(), 2)
        self.assertEqual(
            Notice.objects.get(legacy_notice_id=1000).titre,
            "Les Misérables actualisés",
        )
        self.assertIn("mis_a_jour=", sortie.getvalue())

    def test_notice_modifiee_manuellement_est_preservee_par_import(self):
        self._commande("--apply")
        notice = Notice.objects.get(legacy_notice_id=1000)
        notice.titre = "Titre modifié manuellement"
        notice.couverture_url = "https://manuel.test/couverture.webp"
        notice.modifie_manuellement = True
        notice.save()
        chemin = Path(tempfile.mkdtemp()) / "catalogue_modifie.sql"
        chemin.write_text(
            DUMP.replace("'Les Misérables'", "'Titre PMB'").replace(
                "https://exemple.test/couverture-1000.webp",
                "https://pmb.test/nouvelle.webp",
            ),
            encoding="utf-8",
        )
        sortie = io.StringIO()
        call_command(
            "import_pmb_catalogue",
            f"--source={chemin}",
            "--apply",
            stdout=sortie,
        )
        notice.refresh_from_db()
        self.assertEqual(notice.titre, "Titre modifié manuellement")
        self.assertEqual(
            notice.couverture_url, "https://manuel.test/couverture.webp"
        )
        self.assertTrue(notice.modifie_manuellement)
        self.assertIn("notices_protegees=1", sortie.getvalue())

    def test_reexecution_reetablit_les_relations_serie_editeur(self):
        self._commande("--apply")
        self.assertIsNone(
            Notice.objects.get(legacy_notice_id=1000).serie
        )
        chemin = Path(tempfile.mkdtemp()) / "catalogue_relations.sql"
        chemin.write_text(
            DUMP.replace("(10,'Folio',10,", "(10,'Folio',1,").replace(
                "(1000,'a','Les Misérables','roman','','',0,'',",
                "(1000,'a','Les Misérables','roman','','',1000,'',",
            ),
            encoding="utf-8",
        )
        call_command(
            "import_pmb_catalogue", f"--source={chemin}", "--apply", stdout=io.StringIO()
        )
        notice = Notice.objects.get(legacy_notice_id=1000)
        self.assertEqual(notice.serie.legacy_serie_id, 1000)
        self.assertEqual(
            Collection.objects.get(legacy_collection_id=10).editeur.nom,
            "Gallimard",
        )

    def test_mise_a_jour_de_nombreuses_notices_respecte_les_variables_sql(self):
        tuples = ",".join(
            f"({identifiant},'Titre {identifiant}')"
            for identifiant in range(1, 501)
        )
        dump = (
            "CREATE TABLE `notices` (\n"
            "  `notice_id` int(10) NOT NULL,\n"
            "  `tit1` text DEFAULT NULL\n"
            ") ENGINE=MyISAM;\n"
            f"INSERT INTO `notices` VALUES {tuples};\n"
        )
        chemin = Path(tempfile.mkdtemp()) / "notices_nombreuses.sql"
        chemin.write_text(dump, encoding="utf-8")
        call_command(
            "import_pmb_catalogue", f"--source={chemin}", "--apply",
            stdout=io.StringIO(),
        )
        call_command(
            "import_pmb_catalogue", f"--source={chemin}", "--apply",
            stdout=io.StringIO(),
        )
        self.assertEqual(Notice.objects.count(), 500)
        self.assertEqual(
            Notice.objects.get(legacy_notice_id=500).titre, "Titre 500"
        )

    def test_echec_entre_deux_lots_permet_la_reprise(self):
        from unittest.mock import patch

        origine = Chargeur._inserer

        def interrompre(modele, lot):
            if modele is Exemplaire:
                raise RuntimeError("coupure simulée")
            return origine(modele, lot)

        with patch.object(Chargeur, "_inserer", side_effect=interrompre):
            with self.assertRaises(RuntimeError):
                self._commande("--apply")
        self.assertGreater(Notice.objects.count(), 0)
        self.assertEqual(Exemplaire.objects.count(), 0)
        self._commande("--apply")
        self.assertEqual(Notice.objects.count(), 2)
        self.assertEqual(Exemplaire.objects.count(), 2)
        self.assertEqual(Responsabilite.objects.count(), 1)

    def test_sortie_ne_contient_aucune_donnee(self):
        sortie = self._commande("--apply")
        for interdit in (
            "Hugo",
            "Misérables",
            "000123",
            "Gallimard",
            "Editeur X",
            "couverture-1000",
        ):
            self.assertNotIn(interdit, sortie)

    def test_couverture_data_uri_extraite_en_fichier_local(self):
        png = base64.b64decode(PNG_1X1)
        chemin = Path(tempfile.mkdtemp()) / "catalogue_couverture.sql"
        chemin.write_text(
            DUMP.replace(
                "https://exemple.test/couverture-1000.webp",
                f"data:image/png;base64,{PNG_1X1}",
            ),
            encoding="utf-8",
        )
        with tempfile.TemporaryDirectory() as media_root, self.settings(
            MEDIA_ROOT=media_root
        ):
            sortie = io.StringIO()
            call_command(
                "import_pmb_catalogue",
                f"--source={chemin}",
                "--apply",
                stdout=sortie,
            )
            notice = Notice.objects.get(legacy_notice_id=1000)
            self.assertTrue(
                notice.couverture.name.startswith("catalogue/couvertures/1000-")
            )
            self.assertTrue(notice.couverture.name.endswith(".png"))
            self.assertEqual(notice.couverture_url, "")
            fichier = Path(media_root) / notice.couverture.name
            self.assertTrue(fichier.is_file())
            self.assertEqual(fichier.read_bytes(), png)
            self.assertIn("couvertures: fichiers=1", sortie.getvalue())
            self.assertNotIn(PNG_1X1, sortie.getvalue())

            # Idempotence : même fichier, pas de nouvelle copie.
            avant = notice.couverture.name
            call_command(
                "import_pmb_catalogue",
                f"--source={chemin}",
                "--apply",
                stdout=io.StringIO(),
            )
            self.assertEqual(
                Notice.objects.get(legacy_notice_id=1000).couverture.name,
                avant,
            )
            fichiers = list(
                (Path(media_root) / "catalogue" / "couvertures").iterdir()
            )
            self.assertEqual(len(fichiers), 1)

    def test_couverture_data_uri_dry_run_n_ecrit_aucun_fichier(self):
        chemin = Path(tempfile.mkdtemp()) / "catalogue_couverture.sql"
        chemin.write_text(
            DUMP.replace(
                "https://exemple.test/couverture-1000.webp",
                f"data:image/png;base64,{PNG_1X1}",
            ),
            encoding="utf-8",
        )
        with tempfile.TemporaryDirectory() as media_root, self.settings(
            MEDIA_ROOT=media_root
        ):
            self._commande()
            self.assertEqual(Notice.objects.count(), 0)
            self.assertFalse(
                (Path(media_root) / "catalogue" / "couvertures").exists()
            )

    def test_couverture_url_pmb_et_valeur_invalide_ignorees(self):
        chemin = Path(tempfile.mkdtemp()) / "catalogue_couverture.sql"
        chemin.write_text(
            DUMP.replace(
                "https://exemple.test/couverture-1000.webp",
                "http://ccsa.reseaubibli.fr/getimage.php?notice_id=1000",
            ).replace(
                "2021-02-02 12:00:00','','','1900-01-01'",
                "2021-02-02 12:00:00','','texte invalide','1900-01-01'",
            ),
            encoding="utf-8",
        )
        with tempfile.TemporaryDirectory() as media_root, self.settings(
            MEDIA_ROOT=media_root
        ):
            sortie = io.StringIO()
            call_command(
                "import_pmb_catalogue",
                f"--source={chemin}",
                "--apply",
                stdout=sortie,
            )
            for identifiant in (1000, 1001):
                notice = Notice.objects.get(legacy_notice_id=identifiant)
                self.assertEqual(notice.couverture_url, "")
                self.assertFalse(notice.couverture)
            self.assertIn("pmb_differees=1", sortie.getvalue())
            self.assertIn("ignorees=1", sortie.getvalue())

    def test_couverture_remplacee_supprime_ancien_fichier_local(self):
        chemin_data = Path(tempfile.mkdtemp()) / "catalogue_couverture.sql"
        chemin_data.write_text(
            DUMP.replace(
                "https://exemple.test/couverture-1000.webp",
                f"data:image/png;base64,{PNG_1X1}",
            ),
            encoding="utf-8",
        )
        with tempfile.TemporaryDirectory() as media_root, self.settings(
            MEDIA_ROOT=media_root
        ):
            call_command(
                "import_pmb_catalogue",
                f"--source={chemin_data}",
                "--apply",
                stdout=io.StringIO(),
            )
            ancien = Notice.objects.get(legacy_notice_id=1000).couverture.name
            self.assertTrue((Path(media_root) / ancien).is_file())
            call_command(
                "import_pmb_catalogue",
                f"--source={_dump()}",
                "--apply",
                stdout=io.StringIO(),
            )
            notice = Notice.objects.get(legacy_notice_id=1000)
            self.assertFalse(notice.couverture)
            self.assertEqual(
                notice.couverture_url,
                "https://exemple.test/couverture-1000.webp",
            )
            self.assertFalse((Path(media_root) / ancien).exists())

    def test_limite_borne_les_lignes(self):
        self._commande("--apply", "--limite=1")
        self.assertEqual(Notice.objects.count(), 1)
