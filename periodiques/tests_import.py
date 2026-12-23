"""Tests de l'import PMB des abonnements et de la circulation des périodiques."""
import tempfile
from io import StringIO
from pathlib import Path

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from adherents.models import Adherent
from catalogue.models import Bulletin, Exemplaire, Notice, Site

from .models import (
    Abonnement,
    DestinataireCirculation,
    EtapeCirculation,
    ExemplaireCirculation,
    ListeCirculation,
)

COLONNES_SQL = {
    "abts_status": ["abts_status_id", "abts_status_bulletinage_active"],
    "abts_abts": [
        "abt_id",
        "abt_name",
        "num_notice",
        "location_id",
        "date_debut",
        "date_fin",
        "abt_status",
    ],
    "serialcirc": [
        "id_serialcirc",
        "num_serialcirc_abt",
        "serialcirc_type",
        "serialcirc_virtual",
        "serialcirc_duration",
        "serialcirc_checked",
        "serialcirc_no_ret",
    ],
    "serialcirc_diff": [
        "id_serialcirc_diff",
        "num_serialcirc_diff_serialcirc",
        "serialcirc_diff_empr_type",
        "num_serialcirc_diff_empr",
        "serialcirc_diff_duration",
        "serialcirc_diff_order",
    ],
    "serialcirc_expl": [
        "id_serialcirc_expl",
        "num_serialcirc_expl_id",
        "num_serialcirc_expl_serialcirc",
        "serialcirc_expl_bulletine_date",
        "serialcirc_expl_state_circ",
        "serialcirc_expl_start_date",
    ],
    "serialcirc_circ": [
        "id_serialcirc_circ",
        "num_serialcirc_circ_diff",
        "num_serialcirc_circ_expl",
        "num_serialcirc_circ_empr",
        "serialcirc_circ_order",
        "serialcirc_circ_expected_date",
        "serialcirc_circ_pointed_date",
    ],
}


def _dump(*, retirer_204_et_304=False, avec_tables=True):
    if not avec_tables:
        return "CREATE TABLE `autre` (`x` int);\nINSERT INTO `autre` VALUES (1);\n"
    lignes = []
    for table, colonnes in COLONNES_SQL.items():
        definitions = ",\n".join(
            f"  `{colonne}` varchar(255) NOT NULL DEFAULT ''" for colonne in colonnes
        )
        lignes.append(f"CREATE TABLE `{table}` (\n{definitions}\n) ENGINE=MyISAM;\n")
    lignes.append(
        "INSERT INTO `abts_status` VALUES (1,1),(2,0);\n"
        "INSERT INTO `abts_abts` VALUES "
        "(1,'Revue A',101,13,'2026-01-01','2026-12-31',1),"
        "(2,'Revue B',102,5,'2026-01-01','0000-00-00',2),"
        "(3,'Orpheline',999,13,'2026-01-01','0000-00-00',1);\n"
        "INSERT INTO `serialcirc` VALUES "
        "(10,1,0,0,7,1,0),(11,1,1,1,0,0,0),(12,2,1,0,5,0,1);\n"
        "INSERT INTO `serialcirc_diff` VALUES "
        "(100,10,0,10,0,0),(101,10,0,11,3,1),"
        "(102,10,1,0,0,2),(103,10,0,999,0,3),(104,12,0,12,0,0);\n"
    )
    expl = [
        "(200,301,10,'2026-04-01 10:00:00',1,'2026-04-02')",
        "(201,302,10,'2026-04-03',3,'0000-00-00')",
        "(202,303,10,'0000-00-00',0,'0000-00-00')",
        "(203,399,10,'2026-04-01',0,'0000-00-00')",
    ]
    if not retirer_204_et_304:
        expl.append("(204,304,12,'2026-04-05',0,'0000-00-00')")
    lignes.append("INSERT INTO `serialcirc_expl` VALUES " + ",".join(expl) + ";\n")
    circ = [
        "(300,100,301,10,0,'2026-04-10','2026-04-09')",
        "(301,101,301,11,1,'2026-04-15','0000-00-00')",
        "(302,102,301,0,2,'2026-04-20','0000-00-00')",
        "(303,999,399,10,0,'2026-04-10','0000-00-00')",
    ]
    if not retirer_204_et_304:
        circ.append("(304,104,304,12,0,'2026-05-01','0000-00-00')")
    lignes.append("INSERT INTO `serialcirc_circ` VALUES " + ",".join(circ) + ";\n")
    return "".join(lignes)


class ImportPeriodiquesTest(TestCase):
    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        self.addCleanup(self.dossier.cleanup)
        self.racine = Path(self.dossier.name)
        self.site_anor = Site.objects.create(
            legacy_idlocation=13, libelle="LE 36 - ANOR"
        )
        self.site_fourmies = Site.objects.create(
            legacy_idlocation=5, libelle="Médiathèque de Fourmies"
        )
        self.notice_sv = Notice.objects.create(
            legacy_notice_id=101, titre="Science et Vie", niveau_biblio="s"
        )
        self.notice_lm = Notice.objects.create(
            legacy_notice_id=102, titre="Le Monde", niveau_biblio="s"
        )
        for identifiant, nom in ((10, "Dupont"), (11, "Martin"), (12, "Bertrand")):
            Adherent.objects.create(
                legacy_empr_id=identifiant, nom=nom, prenom="Agent"
            )
        for index in range(1, 5):
            bulletin = Bulletin.objects.create(
                legacy_bulletin_id=700 + index,
                notice=self.notice_sv if index != 4 else self.notice_lm,
                numero=str(index),
            )
            Exemplaire.objects.create(
                legacy_expl_id=300 + index,
                code_barres=f"CB-{300 + index}",
                bulletin=bulletin,
                site=self.site_anor if index != 4 else self.site_fourmies,
            )

    def _fichier(self, contenu, nom="dump.sql"):
        chemin = self.racine / nom
        chemin.write_text(contenu, encoding="utf-8")
        return chemin

    def _appeler(self, chemin, *options):
        sortie = StringIO()
        call_command(
            "import_pmb_periodiques", "--source", str(chemin), *options, stdout=sortie
        )
        return sortie.getvalue()

    def test_simulation_par_defaut_aucune_ecriture(self):
        chemin = self._fichier(_dump())
        rejets = self.racine / "rejets.json"
        sortie = self._appeler(chemin, "--rejets", str(rejets))
        self.assertIn("mode=dry-run : aucune ecriture", sortie)
        self.assertIn("abts_abts: lus=3", sortie)
        self.assertIn("serialcirc: lus=3", sortie)
        self.assertIn("ignores={'destinataires_groupes': 1, 'etats_clotures': 1, 'listes_virtuelles': 1}", sortie)
        for modele in (
            Abonnement,
            ListeCirculation,
            DestinataireCirculation,
            ExemplaireCirculation,
            EtapeCirculation,
        ):
            self.assertEqual(modele.objects.count(), 0)
        contenu_rejets = rejets.read_text(encoding="utf-8")
        self.assertNotIn("Dupont", contenu_rejets)
        self.assertNotIn("Revue A", contenu_rejets)
        self.assertNotIn("Dupont", sortie)
        self.assertNotIn("Revue A", sortie)

    def test_apply_mappe_les_donnees_et_est_idempotent(self):
        chemin = self._fichier(_dump())
        sortie = self._appeler(chemin, "--apply")
        self.assertIn("mode=apply", sortie)
        self.assertIn("orphelins=", sortie)
        self.assertIn("abonnement.notice", sortie)
        self.assertIn("suivi.exemplaire", sortie)
        self.assertEqual(Abonnement.objects.count(), 2)
        self.assertEqual(ListeCirculation.objects.count(), 2)
        self.assertEqual(DestinataireCirculation.objects.count(), 3)
        self.assertEqual(ExemplaireCirculation.objects.count(), 3)
        self.assertEqual(EtapeCirculation.objects.count(), 3)
        abo_a = Abonnement.objects.get(legacy_abt_id=1)
        abo_b = Abonnement.objects.get(legacy_abt_id=2)
        self.assertEqual(abo_a.nom, "Revue A")
        self.assertTrue(abo_a.actif)
        self.assertEqual(abo_a.periodique, self.notice_sv)
        self.assertEqual(abo_a.site, self.site_anor)
        self.assertFalse(abo_b.actif)
        liste_anor = ListeCirculation.objects.get(legacy_serialcirc_id=10)
        self.assertEqual(liste_anor.type_circulation, "rotative")
        self.assertTrue(liste_anor.pointage_obligatoire)
        self.assertFalse(liste_anor.sans_retour)
        self.assertEqual(liste_anor.duree_consultation, 7)
        liste_fourmies = ListeCirculation.objects.get(legacy_serialcirc_id=12)
        self.assertEqual(liste_fourmies.type_circulation, "etoile")
        self.assertTrue(liste_fourmies.sans_retour)
        self.assertEqual(liste_fourmies.duree_consultation, 5)
        self.assertFalse(ListeCirculation.objects.filter(legacy_serialcirc_id=11).exists())
        dest = DestinataireCirculation.objects.get(legacy_serialcirc_diff_id=101)
        self.assertEqual(dest.ordre, 1)
        self.assertEqual(dest.duree_consultation, 3)
        self.assertIsNone(
            DestinataireCirculation.objects.get(
                legacy_serialcirc_diff_id=100
            ).duree_consultation
        )
        suivi = ExemplaireCirculation.objects.get(legacy_serialcirc_expl_id=200)
        self.assertEqual(suivi.etat, ExemplaireCirculation.Etat.EN_CIRCULATION)
        self.assertEqual(str(suivi.date_debut), "2026-04-02")
        self.assertEqual(suivi.date_bulletinage.year, 2026)
        self.assertEqual(suivi.date_bulletinage.hour, 10)
        suivi_attente = ExemplaireCirculation.objects.get(
            legacy_serialcirc_expl_id=202
        )
        self.assertEqual(
            suivi_attente.etat, ExemplaireCirculation.Etat.A_FAIRE_CIRCULER
        )
        self.assertFalse(
            ExemplaireCirculation.objects.filter(legacy_serialcirc_expl_id=201).exists()
        )
        etape = EtapeCirculation.objects.get(legacy_serialcirc_circ_id=300)
        self.assertEqual(str(etape.date_prevue), "2026-04-10")
        self.assertEqual(str(etape.date_pointage), "2026-04-09")
        self.assertIsNone(
            EtapeCirculation.objects.get(legacy_serialcirc_circ_id=301).date_pointage
        )
        # Deuxième exécution : idempotence.
        sortie2 = self._appeler(chemin, "--apply")
        self.assertIn("crees=0", sortie2)
        self.assertEqual(Abonnement.objects.count(), 2)
        self.assertEqual(EtapeCirculation.objects.count(), 3)

    def test_purge_legacy_absent_preserve_les_saisies_natives(self):
        chemin = self._fichier(_dump())
        self._appeler(chemin, "--apply")
        # Saisies natives (sans identifiant PMB) : ne doivent jamais être purgées.
        abo_natif = Abonnement.objects.create(
            nom="Abo natif", periodique=self.notice_sv, site=self.site_anor
        )
        liste_native = ListeCirculation.objects.create(abonnement=abo_natif)
        dest_natif = DestinataireCirculation.objects.create(
            liste=liste_native, adherent=Adherent.objects.get(legacy_empr_id=12)
        )
        bulletin = Bulletin.objects.create(
            legacy_bulletin_id=799, notice=self.notice_sv, numero="99"
        )
        ex_natif = Exemplaire.objects.create(
            legacy_expl_id=3999,
            code_barres="CB-NATIF",
            bulletin=bulletin,
            site=self.site_anor,
        )
        suivi_natif = ExemplaireCirculation.objects.create(
            exemplaire=ex_natif, liste=liste_native
        )
        EtapeCirculation.objects.create(
            exemplaire_circulation=suivi_natif,
            destinataire=dest_natif,
            ordre=0,
        )
        chemin2 = self._fichier(
            _dump(retirer_204_et_304=True), nom="dump2.sql"
        )
        sortie = self._appeler(chemin2, "--apply")
        self.assertIn("purges=", sortie)
        self.assertFalse(
            ExemplaireCirculation.objects.filter(
                legacy_serialcirc_expl_id=204
            ).exists()
        )
        self.assertFalse(
            EtapeCirculation.objects.filter(legacy_serialcirc_circ_id=304).exists()
        )
        for objet in (abo_natif, liste_native, dest_natif, suivi_natif):
            self.assertTrue(type(objet).objects.filter(pk=objet.pk).exists())
        self.assertTrue(EtapeCirculation.objects.filter(exemplaire_circulation=suivi_natif).exists())
        self.assertTrue(
            ExemplaireCirculation.objects.filter(legacy_serialcirc_expl_id=200).exists()
        )

    def test_limite_sans_purge(self):
        chemin = self._fichier(_dump())
        self._appeler(chemin, "--apply")
        sortie = self._appeler(chemin, "--apply", "--limite", "1")
        self.assertIn("mode=apply", sortie)
        self.assertNotIn("purges=", sortie)
        self.assertTrue(
            ExemplaireCirculation.objects.filter(legacy_serialcirc_expl_id=204).exists()
        )

    def test_tables_absentes_tolerees(self):
        chemin = self._fichier(_dump(avec_tables=False))
        sortie = self._appeler(chemin)
        self.assertIn("mode=dry-run", sortie)
        self.assertIn("abts_abts: lus=0", sortie)
        self.assertEqual(Abonnement.objects.count(), 0)

    def test_source_introuvable_et_limite_invalide(self):
        with self.assertRaises(CommandError):
            self._appeler(self.racine / "absent.sql")
        chemin = self._fichier(_dump(avec_tables=False))
        with self.assertRaises(CommandError):
            self._appeler(chemin, "--limite", "0")
