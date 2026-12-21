"""Tests de l'import des prêts PMB (dump synthétique, aucune donnée réelle)."""
import io
import json
import tempfile
from datetime import UTC, date, datetime
from pathlib import Path

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from adherents.models import Adherent
from catalogue.models import Bulletin, Exemplaire, Notice
from prets.models import Pret, PretArchive

DUMP = """-- MariaDB dump fictif
CREATE TABLE `pret` (
  `pret_idempr` int(10) unsigned NOT NULL DEFAULT 0,
  `pret_idexpl` int(10) unsigned NOT NULL DEFAULT 0,
  `pret_date` datetime NOT NULL DEFAULT '0000-00-00 00:00:00',
  `pret_retour` date DEFAULT NULL,
  `pret_arc_id` int(10) unsigned NOT NULL DEFAULT 0,
  `niveau_relance` int(1) NOT NULL DEFAULT 0,
  `date_relance` date DEFAULT '0000-00-00',
  `printed` int(1) NOT NULL DEFAULT 0,
  `retour_initial` date DEFAULT '0000-00-00',
  `cpt_prolongation` int(1) NOT NULL DEFAULT 0,
  `pret_temp` varchar(50) NOT NULL DEFAULT '',
  `short_loan_flag` int(1) NOT NULL DEFAULT 0,
  `pret_pnb_flag` int(1) unsigned NOT NULL DEFAULT 0,
  PRIMARY KEY (`pret_idexpl`)
) ENGINE=MyISAM;
INSERT INTO `pret` VALUES
(10,101,'2025-01-10 10:00:00','2025-02-10',0,1,'2025-02-01',1,'2025-02-10',2,'',0,0),
(10,102,'2999-01-01 10:00:00','2999-02-01',0,0,'0000-00-00',0,'0000-00-00',0,'',0,0),
(11,103,'0000-00-00 00:00:00','0000-00-00',0,0,'0000-00-00',0,'0000-00-00',0,'',0,0),
(99,999,'2025-01-01 09:00:00','2025-01-20',0,0,'0000-00-00',0,'0000-00-00',0,'',0,0),
(0,104,'2025-01-01 09:00:00','2025-01-20',0,0,'0000-00-00',0,'0000-00-00',0,'',0,0);
CREATE TABLE `pret_archive` (
  `arc_id` int(10) unsigned NOT NULL AUTO_INCREMENT,
  `arc_debut` datetime DEFAULT '0000-00-00 00:00:00',
  `arc_fin` datetime DEFAULT NULL,
  `arc_id_empr` int(10) unsigned NOT NULL DEFAULT 0,
  `arc_empr_cp` varchar(10) NOT NULL DEFAULT '',
  `arc_empr_ville` varchar(255) NOT NULL DEFAULT '',
  `arc_empr_prof` varchar(255) NOT NULL DEFAULT '',
  `arc_empr_categ` smallint(5) unsigned DEFAULT 0,
  `arc_groupe` varchar(255) NOT NULL DEFAULT '',
  `arc_expl_id` int(10) unsigned NOT NULL DEFAULT 0,
  `arc_expl_notice` int(10) unsigned NOT NULL DEFAULT 0,
  `arc_expl_bulletin` int(10) unsigned NOT NULL DEFAULT 0,
  `arc_expl_cote` varchar(255) NOT NULL DEFAULT '',
  `arc_cpt_prolongation` int(1) unsigned NOT NULL DEFAULT 0,
  PRIMARY KEY (`arc_id`)
) ENGINE=MyISAM;
INSERT INTO `pret_archive` VALUES
(1,'2015-01-19 09:23:55','2015-01-19 09:29:55',10,'59610','Fourmies','ProfSecret',2,'GroupeSecret',101,501,0,'COTE-PERSO',2),
(2,'2016-01-01 10:00:00',NULL,99,'75001','Paris','AutreSecret',1,'',102,502,0,'',0),
(3,'0000-00-00 00:00:00','0000-00-00 00:00:00',0,'','','',0,'',0,0,0,'',0);
"""

INTERDITS = (
    "ProfSecret",
    "AutreSecret",
    "Fourmies",
    "59610",
    "75001",
    "COTE-PERSO",
    "GroupeSecret",
    "TITRE-MARQUEUR",
    "Dupont",
    "CB10",
)

CHAMPS_ARCHIVE = {
    "id",
    "legacy_arc_id",
    "date_debut",
    "date_fin",
    "legacy_idempr",
    "legacy_idexpl",
    "legacy_idnotice",
    "legacy_idbulletin",
    "nb_prolongations",
    "adherent_id",
    "exemplaire_id",
    "notice_id",
    "bulletin_id",
}


def _dump(contenu: str = DUMP) -> Path:
    dossier = Path(tempfile.mkdtemp())
    chemin = dossier / "prets_fictifs.sql"
    chemin.write_text(contenu, encoding="utf-8")
    return chemin


class ImportPretsCommandeTest(TestCase):
    def setUp(self):
        self.marie = Adherent.objects.create(
            legacy_empr_id=10,
            nom="Dupont",
            prenom="Marie",
            code_barres="CB10",
        )
        self.paul = Adherent.objects.create(
            legacy_empr_id=11, nom="Martin", prenom="Paul"
        )
        self.notice = Notice.objects.create(
            legacy_notice_id=501, titre="TITRE-MARQUEUR"
        )
        self.bulletin = Bulletin.objects.create(
            legacy_bulletin_id=601, notice=self.notice, titre="Bulletin"
        )
        self.expl_101 = Exemplaire.objects.create(
            legacy_expl_id=101,
            code_barres="EX101",
            notice=self.notice,
            cote="COTE-1",
        )
        self.expl_102 = Exemplaire.objects.create(
            legacy_expl_id=102, code_barres="EX102", notice=self.notice
        )
        self.expl_103 = Exemplaire.objects.create(
            legacy_expl_id=103, code_barres="EX103", notice=self.notice
        )

    def _commande(self, *options, dump=None):
        sortie = io.StringIO()
        call_command(
            "import_pmb_prets",
            f"--source={dump or _dump()}",
            *options,
            stdout=sortie,
        )
        return sortie.getvalue()

    def test_simulation_par_defaut_aucune_ecriture(self):
        sortie = self._commande()
        self.assertEqual(Pret.objects.count(), 0)
        self.assertEqual(PretArchive.objects.count(), 0)
        self.assertIn("mode=dry-run : aucune ecriture", sortie)
        self.assertIn("pret_lus=5 pret_rejets=1", sortie)
        self.assertIn("pret_archive_lus=3 pret_archive_rejets=0", sortie)
        self.assertIn("purge_simulee=0", sortie)
        self.assertIn("'pret.adherent': 1", sortie)
        self.assertIn("'pret.exemplaire': 1", sortie)
        self.assertIn("'pret_archive.adherent': 1", sortie)
        self.assertIn("'pret_archive.notice': 1", sortie)
        for interdit in INTERDITS:
            with self.subTest(interdit=interdit):
                self.assertNotIn(interdit, sortie)

    def test_apply_cree_les_prets_et_resout_les_liens(self):
        sortie = self._commande("--apply")
        self.assertIn("mode=apply", sortie)
        self.assertEqual(Pret.objects.count(), 4)
        self.assertEqual(PretArchive.objects.count(), 3)

        pret = Pret.objects.get(legacy_idexpl=101)
        self.assertEqual(pret.adherent, self.marie)
        self.assertEqual(pret.exemplaire, self.expl_101)
        self.assertEqual(pret.legacy_idempr, 10)
        self.assertEqual(
            pret.date_pret, datetime(2025, 1, 10, 10, tzinfo=UTC)
        )
        self.assertEqual(pret.date_retour_prevue, date(2025, 2, 10))
        self.assertEqual(pret.date_retour_initiale, date(2025, 2, 10))
        self.assertEqual(pret.niveau_relance, 1)
        self.assertEqual(pret.date_relance, date(2025, 2, 1))
        self.assertEqual(pret.nb_prolongations, 2)
        self.assertFalse(pret.pret_court)
        self.assertFalse(pret.pret_pnb)
        self.assertTrue(pret.est_en_retard)
        self.assertGreater(pret.jours_retard, 0)

        a_jour = Pret.objects.get(legacy_idexpl=102)
        self.assertEqual(a_jour.adherent, self.marie)
        self.assertEqual(a_jour.date_retour_prevue, date(2999, 2, 1))
        self.assertFalse(a_jour.est_en_retard)
        self.assertEqual(a_jour.jours_retard, 0)

        dates_nulles = Pret.objects.get(legacy_idexpl=103)
        self.assertIsNone(dates_nulles.date_pret)
        self.assertIsNone(dates_nulles.date_retour_prevue)
        self.assertIsNone(dates_nulles.date_retour_initiale)
        self.assertIsNone(dates_nulles.date_relance)
        self.assertFalse(dates_nulles.est_en_retard)
        self.assertEqual(dates_nulles.adherent, self.paul)

        orphelin = Pret.objects.get(legacy_idexpl=999)
        self.assertIsNone(orphelin.adherent)
        self.assertIsNone(orphelin.exemplaire)
        self.assertEqual(orphelin.legacy_idempr, 99)

        archive = PretArchive.objects.get(legacy_arc_id=1)
        self.assertEqual(archive.adherent, self.marie)
        self.assertEqual(archive.exemplaire, self.expl_101)
        self.assertEqual(archive.notice, self.notice)
        self.assertIsNone(archive.bulletin)
        self.assertEqual(
            archive.date_debut, datetime(2015, 1, 19, 9, 23, 55, tzinfo=UTC)
        )
        self.assertEqual(
            archive.date_fin, datetime(2015, 1, 19, 9, 29, 55, tzinfo=UTC)
        )
        self.assertEqual(archive.nb_prolongations, 2)
        self.assertEqual(archive.duree_jours, 0)
        self.assertEqual(archive.legacy_idempr, 10)
        self.assertEqual(archive.legacy_idexpl, 101)
        self.assertEqual(archive.legacy_idnotice, 501)
        self.assertEqual(archive.legacy_idbulletin, 0)
        self.assertEqual(
            {champ.attname for champ in PretArchive._meta.get_fields()
             if champ.concrete},
            CHAMPS_ARCHIVE,
        )
        self.assertFalse(hasattr(archive, "arc_empr_prof"))
        self.assertFalse(hasattr(archive, "arc_groupe"))

        archive_orpheline = PretArchive.objects.get(legacy_arc_id=2)
        self.assertIsNone(archive_orpheline.adherent)
        self.assertIsNone(archive_orpheline.notice)
        self.assertEqual(archive_orpheline.exemplaire, self.expl_102)
        self.assertIsNone(archive_orpheline.date_fin)
        self.assertIsNone(archive_orpheline.duree_jours)

        archive_nulle = PretArchive.objects.get(legacy_arc_id=3)
        self.assertIsNone(archive_nulle.date_debut)
        self.assertIsNone(archive_nulle.date_fin)
        self.assertIsNone(archive_nulle.adherent)
        self.assertEqual(archive_nulle.legacy_idempr, 0)

        self.assertIn("orphelins={'pret.adherent': 1, 'pret.exemplaire': 1, "
                      "'pret_archive.adherent': 1, 'pret_archive.notice': 1}",
                      sortie)
        for interdit in INTERDITS:
            with self.subTest(interdit=interdit):
                self.assertNotIn(interdit, sortie)

    def test_rejets_fichier_local_sans_valeur_personnelle(self):
        chemin_rejets = Path(tempfile.mkdtemp()) / "rejets.json"
        sortie = self._commande(
            "--apply", f"--rejets={chemin_rejets}"
        )
        self.assertIn("rejets detailles dans", sortie)
        contenu = chemin_rejets.read_text(encoding="utf-8")
        rejets = json.loads(contenu)
        self.assertEqual(
            rejets, [{"table": "pret", "motif": "identifiant invalide"}]
        )
        self.assertNotIn("ProfSecret", contenu)
        self.assertNotIn("Dupont", contenu)

    def test_rejets_signales_sans_valeurs(self):
        dump = DUMP.replace(
            "(10,102,'2999-01-01 10:00:00','2999-02-01',0,0,'0000-00-00',0,"
            "'0000-00-00',0,'',0,0),",
            "(10,102,'2999-01-01 10:00:00','2999-02-01',0,0,'0000-00-00',0,"
            "'0000-00-00',0,'',0,0),"
            "(0,105,'2025-01-01 09:00:00','2025-01-20',0,0,'0000-00-00',0,"
            "'0000-00-00',0,'',0,0),",
        )
        chemin_rejets = Path(tempfile.mkdtemp()) / "rejets.json"
        sortie = self._commande(
            "--apply", f"--rejets={chemin_rejets}", dump=_dump(dump)
        )
        self.assertIn("rejets=2", sortie)
        rejets = json.loads(chemin_rejets.read_text(encoding="utf-8"))
        self.assertEqual(
            rejets,
            [
                {"table": "pret", "motif": "identifiant invalide"},
                {"table": "pret", "motif": "identifiant invalide"},
            ],
        )
        self.assertNotIn("ProfSecret", json.dumps(rejets))

    def test_apply_idempotent_et_mise_a_jour(self):
        self._commande("--apply")
        sortie = self._commande("--apply")
        self.assertEqual(Pret.objects.count(), 4)
        self.assertEqual(PretArchive.objects.count(), 3)
        self.assertIn("crees=0 mis_a_jour=4", sortie)
        self.assertIn("nouveaux=0 mis_a_jour=3", sortie)

        dump = DUMP.replace(
            "(10,101,'2025-01-10 10:00:00','2025-02-10',0,1,'2025-02-01',1,"
            "'2025-02-10',2,'',0,0)",
            "(10,101,'2025-01-10 10:00:00','2025-03-10',0,3,'2025-02-01',1,"
            "'2025-02-10',4,'',0,1)",
        )
        self._commande("--apply", dump=_dump(dump))
        pret = Pret.objects.get(legacy_idexpl=101)
        self.assertEqual(pret.date_retour_prevue, date(2025, 3, 10))
        self.assertEqual(pret.niveau_relance, 3)
        self.assertEqual(pret.nb_prolongations, 4)
        self.assertTrue(pret.pret_pnb)
        self.assertEqual(Pret.objects.count(), 4)
        self.assertEqual(PretArchive.objects.count(), 3)

    def test_apply_purge_les_prets_disparus_de_la_source(self):
        self._commande("--apply")
        dump = """CREATE TABLE `pret` (
  `pret_idempr` int(10) unsigned NOT NULL DEFAULT 0,
  `pret_idexpl` int(10) unsigned NOT NULL DEFAULT 0,
  `pret_date` datetime NOT NULL DEFAULT '0000-00-00 00:00:00',
  `pret_retour` date DEFAULT NULL
) ENGINE=MyISAM;
INSERT INTO `pret` VALUES (10,101,'2025-01-10 10:00:00','2025-02-10');
"""
        sortie = self._commande("--apply", dump=_dump(dump))
        self.assertIn("purge=3", sortie)
        self.assertEqual(
            list(Pret.objects.values_list("legacy_idexpl", flat=True)), [101]
        )
        self.assertEqual(PretArchive.objects.count(), 3)

    def test_table_pret_absente_ne_purge_pas(self):
        self._commande("--apply")
        dump = """CREATE TABLE `pret_archive` (
  `arc_id` int(10) unsigned NOT NULL AUTO_INCREMENT,
  `arc_debut` datetime DEFAULT '0000-00-00 00:00:00',
  `arc_fin` datetime DEFAULT NULL,
  `arc_id_empr` int(10) unsigned NOT NULL DEFAULT 0,
  `arc_expl_id` int(10) unsigned NOT NULL DEFAULT 0,
  `arc_expl_notice` int(10) unsigned NOT NULL DEFAULT 0,
  `arc_expl_bulletin` int(10) unsigned NOT NULL DEFAULT 0,
  `arc_cpt_prolongation` int(1) unsigned NOT NULL DEFAULT 0,
  PRIMARY KEY (`arc_id`)
) ENGINE=MyISAM;
INSERT INTO `pret_archive` VALUES
(1,'2015-01-19 09:23:55','2015-01-19 09:29:55',10,101,501,0,2);
"""
        sortie = self._commande("--apply", dump=_dump(dump))
        self.assertIn("purge=non_verifiee (table pret absente)", sortie)
        self.assertEqual(Pret.objects.count(), 4)
        self.assertEqual(PretArchive.objects.count(), 3)

    def test_table_pret_vide_purge_tous_les_encours(self):
        self._commande("--apply")
        dump = """CREATE TABLE `pret` (
  `pret_idempr` int(10) unsigned NOT NULL DEFAULT 0,
  `pret_idexpl` int(10) unsigned NOT NULL DEFAULT 0
) ENGINE=MyISAM;
"""
        sortie = self._commande("--apply", dump=_dump(dump))
        self.assertIn("purge=4", sortie)
        self.assertEqual(Pret.objects.count(), 0)

    def test_limite_borne_les_lignes_et_empeche_la_purge(self):
        sortie = self._commande("--apply", "--limite=1")
        self.assertEqual(Pret.objects.count(), 1)
        self.assertEqual(PretArchive.objects.count(), 1)
        self.assertEqual(Pret.objects.get().legacy_idexpl, 101)
        self.assertEqual(PretArchive.objects.get().legacy_arc_id, 1)
        self.assertIn("purge=ignoree (--limite)", sortie)

    def test_limite_empeche_la_purge_d_un_encours_existant(self):
        self._commande("--apply")
        dump = """CREATE TABLE `pret` (
  `pret_idempr` int(10) unsigned NOT NULL DEFAULT 0,
  `pret_idexpl` int(10) unsigned NOT NULL DEFAULT 0,
  `pret_date` datetime NOT NULL DEFAULT '0000-00-00 00:00:00',
  `pret_retour` date DEFAULT NULL
) ENGINE=MyISAM;
INSERT INTO `pret` VALUES
(10,101,'2025-01-10 10:00:00','2025-02-10'),
(10,108,'2025-01-10 10:00:00','2025-02-10');
"""
        sortie = self._commande("--apply", "--limite=1", dump=_dump(dump))
        self.assertIn("purge=ignoree (--limite)", sortie)
        self.assertEqual(Pret.objects.count(), 4)
        self.assertFalse(Pret.objects.filter(legacy_idexpl=108).exists())

    def test_insert_colonnes_explicites_sous_ensemble(self):
        dump = """INSERT INTO `pret` (`pret_idexpl`, `pret_idempr`, `pret_date`,
`pret_retour`, `cpt_prolongation`) VALUES
(101,10,'2025-02-01 08:00:00','2025-03-01',1);
"""
        self._commande("--apply", dump=_dump(dump))
        pret = Pret.objects.get()
        self.assertEqual(pret.legacy_idexpl, 101)
        self.assertEqual(pret.adherent, self.marie)
        self.assertEqual(pret.exemplaire, self.expl_101)
        self.assertEqual(pret.date_retour_prevue, date(2025, 3, 1))
        self.assertEqual(pret.nb_prolongations, 1)
        self.assertEqual(pret.niveau_relance, 0)
        self.assertEqual(pret.date_retour_initiale, None)

    def test_dates_fuseau_utc_et_heure_d_ete(self):
        dump = """CREATE TABLE `pret` (
  `pret_idempr` int(10) unsigned NOT NULL DEFAULT 0,
  `pret_idexpl` int(10) unsigned NOT NULL DEFAULT 0,
  `pret_date` datetime NOT NULL DEFAULT '0000-00-00 00:00:00',
  `pret_retour` date DEFAULT NULL
) ENGINE=MyISAM;
INSERT INTO `pret` VALUES (10,109,'2025-07-01 12:30:45','2025-08-01');
"""
        self._commande("--apply", dump=_dump(dump))
        pret = Pret.objects.get(legacy_idexpl=109)
        self.assertEqual(pret.date_pret, datetime(2025, 7, 1, 12, 30, 45, tzinfo=UTC))
        self.assertTrue(timezone.is_aware(pret.date_pret))
