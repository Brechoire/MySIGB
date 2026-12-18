"""Tests du parseur de dumps SQL PMB (données synthétiques uniquement)."""
import json
import tempfile
from pathlib import Path

from django.core.management.base import CommandError
from django.test import SimpleTestCase

from catalogue import parsing
from catalogue.management.commands.import_pmb_catalogue import extraire

CREATE_SERIES = """CREATE TABLE `series` (
  `serie_id` smallint(5) unsigned NOT NULL,
  `serie_name` varchar(255) NOT NULL
) ENGINE=MyISAM;
"""


class DecouperValeursTest(SimpleTestCase):
    def test_echappements_mysql(self):
        self.assertEqual(
            parsing.decouper_valeurs(r"(1,'a\nb\rc\td\0e\Zf')"),
            [1, "a\nb\rc\td\x00e\x1af"],
        )

    def test_apostrophe_echappee_et_doublee(self):
        self.assertEqual(
            parsing.decouper_valeurs(r"(1,'l\'été','l''été')"),
            [1, "l'été", "l'été"],
        )

    def test_backslash_litteral(self):
        self.assertEqual(
            parsing.decouper_valeurs(r"(1,'C:\\dossier')")[1],
            "C:\\dossier",
        )

    def test_pourcentage_et_souligne_conservent_le_backslash(self):
        self.assertEqual(
            parsing.decouper_valeurs(r"(1,'100\%','a\_b')"),
            [1, r"100\%", r"a\_b"],
        )

    def test_chaine_non_terminee(self):
        with self.assertRaises(ValueError):
            parsing.decouper_valeurs("(1,'abc)")


class InstructionCompleteTest(SimpleTestCase):
    def test_instruction_simple(self):
        self.assertTrue(
            parsing.instruction_complete("INSERT INTO `t` VALUES (1,'a');")
        )

    def test_point_virgule_dans_une_chaine(self):
        self.assertFalse(
            parsing.instruction_complete("INSERT INTO `t` VALUES (1,'a;b')")
        )

    def test_instruction_multiligne(self):
        self.assertFalse(
            parsing.instruction_complete("INSERT INTO `t` VALUES (1,'a'),\n")
        )
        self.assertTrue(
            parsing.instruction_complete(
                "INSERT INTO `t` VALUES (1,'a'),\n(2,'b');"
            )
        )

    def test_point_virgule_dans_un_commentaire(self):
        self.assertFalse(
            parsing.instruction_complete(
                "INSERT INTO `t` VALUES (1,'a') -- ;\n"
            )
        )
        self.assertTrue(
            parsing.instruction_complete(
                "INSERT INTO `t` VALUES (1,'a') -- ;\n;"
            )
        )

    def test_apostrophe_doublee(self):
        self.assertFalse(
            parsing.instruction_complete("INSERT INTO `t` VALUES (1,'l''a;b')")
        )
        self.assertTrue(
            parsing.instruction_complete("INSERT INTO `t` VALUES (1,'l''a;b');")
        )


class ColonnesInsertTest(SimpleTestCase):
    def test_colonnes_explicites(self):
        self.assertEqual(
            parsing.colonnes_insert("(`serie_name`, `serie_id`)"),
            ["serie_name", "serie_id"],
        )


class ExtraireTest(SimpleTestCase):
    def _extraire(self, dump):
        dossier = Path(tempfile.mkdtemp())
        source = dossier / "dump.sql"
        source.write_text(dump, encoding="utf-8")
        compteurs, rejets = extraire(source, dossier)
        chemin = dossier / "series.jsonl"
        lignes = []
        if chemin.exists():
            lignes = [
                json.loads(ligne)
                for ligne in chemin.read_text(encoding="utf-8").splitlines()
            ]
        return compteurs, rejets, lignes

    def test_insert_multiligne(self):
        compteurs, rejets, lignes = self._extraire(
            CREATE_SERIES
            + "INSERT INTO `series` VALUES (1,'Une'),(2,'Deux'),\n(3,'Trois');\n"
        )
        self.assertEqual(compteurs["series"], 3)
        self.assertEqual(rejets, [])
        self.assertEqual(
            [ligne["serie_id"] for ligne in lignes], [1, 2, 3]
        )

    def test_colonnes_explicites_inversees(self):
        compteurs, rejets, lignes = self._extraire(
            CREATE_SERIES
            + "INSERT INTO `series` (`serie_name`,`serie_id`) VALUES ('Trois',3);\n"
        )
        self.assertEqual(compteurs["series"], 1)
        self.assertEqual(rejets, [])
        self.assertEqual(
            lignes, [{"serie_id": 3, "serie_name": "Trois"}]
        )

    def test_colonnes_explicites_sans_create(self):
        compteurs, rejets, lignes = self._extraire(
            "INSERT INTO `series` (`serie_id`,`serie_name`) VALUES (1,'Une');\n"
        )
        self.assertEqual(compteurs["series"], 1)
        self.assertEqual(rejets, [])
        self.assertEqual(lignes, [{"serie_id": 1, "serie_name": "Une"}])

    def test_insert_ignore(self):
        compteurs, rejets, lignes = self._extraire(
            CREATE_SERIES
            + "INSERT IGNORE INTO `series` VALUES (1,'Une');\n"
        )
        self.assertEqual(compteurs["series"], 1)
        self.assertEqual(rejets, [])
        self.assertEqual(lignes, [{"serie_id": 1, "serie_name": "Une"}])

    def test_echappement_nouvelle_ligne(self):
        compteurs, rejets, lignes = self._extraire(
            CREATE_SERIES
            + r"INSERT INTO `series` VALUES (1,'Ligne1\nLigne2');" + "\n"
        )
        self.assertEqual(compteurs["series"], 1)
        self.assertEqual(rejets, [])
        self.assertEqual(lignes[0]["serie_name"], "Ligne1\nLigne2")

    def test_point_virgule_dans_une_chaine(self):
        compteurs, rejets, lignes = self._extraire(
            CREATE_SERIES + "INSERT INTO `series` VALUES (1,'a;b');\n"
        )
        self.assertEqual(compteurs["series"], 1)
        self.assertEqual(rejets, [])
        self.assertEqual(lignes[0]["serie_name"], "a;b")

    def test_values_sur_la_ligne_suivante(self):
        compteurs, rejets, lignes = self._extraire(
            CREATE_SERIES + "INSERT INTO `series`\nVALUES (1,'Une');\n"
        )
        self.assertEqual(compteurs["series"], 1)
        self.assertEqual(rejets, [])
        self.assertEqual(lignes, [{"serie_id": 1, "serie_name": "Une"}])

    def test_colonnes_explicites_multilignes(self):
        compteurs, rejets, lignes = self._extraire(
            CREATE_SERIES
            + "INSERT INTO `series` (`serie_id`,\n`serie_name`) VALUES (1,'Une');\n"
        )
        self.assertEqual(compteurs["series"], 1)
        self.assertEqual(rejets, [])
        self.assertEqual(lignes, [{"serie_id": 1, "serie_name": "Une"}])

    def test_deux_instructions_sur_une_ligne(self):
        compteurs, rejets, lignes = self._extraire(
            CREATE_SERIES
            + "INSERT INTO `series` VALUES (1,'Une');"
            + "INSERT INTO `series` VALUES (2,'Deux');\n"
        )
        self.assertEqual(compteurs["series"], 2)
        self.assertEqual(rejets, [])
        self.assertEqual(
            [ligne["serie_id"] for ligne in lignes], [1, 2]
        )

    def test_instruction_incomplete_en_fin_de_fichier(self):
        compteurs, rejets, lignes = self._extraire(
            CREATE_SERIES + "INSERT INTO `series` VALUES (1,'Une')\n"
        )
        self.assertEqual(compteurs["series"], 0)
        self.assertEqual(compteurs["rejets"], 1)
        self.assertEqual(lignes, [])
        self.assertEqual(rejets[0]["motif"], "instruction non terminée")

    def test_instruction_ciblee_apres_instruction_ignoree_sur_la_meme_ligne(self):
        compteurs, rejets, lignes = self._extraire(
            CREATE_SERIES
            + "SET NAMES utf8mb4; INSERT INTO `series` VALUES (1,'Une');\n"
        )
        self.assertEqual(compteurs["series"], 1)
        self.assertEqual(rejets, [])
        self.assertEqual(lignes, [{"serie_id": 1, "serie_name": "Une"}])

    def test_instruction_ciblee_apres_plusieurs_instructions_ignorees(self):
        compteurs, rejets, lignes = self._extraire(
            CREATE_SERIES
            + "LOCK TABLES `series` WRITE; SET NAMES utf8mb4;"
            + "INSERT INTO `series` VALUES (2,'Deux');\n"
        )
        self.assertEqual(compteurs["series"], 1)
        self.assertEqual(rejets, [])
        self.assertEqual(lignes, [{"serie_id": 2, "serie_name": "Deux"}])

    def test_ligne_ignoree_multiligne_suivie_d_une_instruction_ciblee(self):
        compteurs, rejets, lignes = self._extraire(
            CREATE_SERIES
            + "INSERT INTO `autre` VALUES (1,'x'),\n(2,'y');"
            + "INSERT INTO `series` VALUES (3,'Trois');\n"
        )
        self.assertEqual(compteurs["series"], 1)
        self.assertEqual(rejets, [])
        self.assertEqual(lignes, [{"serie_id": 3, "serie_name": "Trois"}])

    def test_instruction_ciblee_apres_commentaire_sur_la_meme_ligne(self):
        compteurs, rejets, lignes = self._extraire(
            CREATE_SERIES
            + "/* commentaire */ INSERT INTO `series` VALUES (4,'Quatre');\n"
        )
        self.assertEqual(compteurs["series"], 1)
        self.assertEqual(rejets, [])
        self.assertEqual(lignes, [{"serie_id": 4, "serie_name": "Quatre"}])

    def test_commentaire_final_ignore(self):
        compteurs, rejets, lignes = self._extraire(
            CREATE_SERIES + "INSERT INTO `series` VALUES (1,'Une'); -- fin\n"
        )
        self.assertEqual(compteurs["series"], 1)
        self.assertEqual(rejets, [])
        self.assertEqual(lignes, [{"serie_id": 1, "serie_name": "Une"}])

    def test_instruction_trop_volumineuse(self):
        dossier = Path(tempfile.mkdtemp())
        source = dossier / "dump.sql"
        source.write_text(
            CREATE_SERIES
            + "INSERT INTO `series` VALUES (1,'" + "a" * 300 + "')\n",
            encoding="utf-8",
        )
        with self.assertRaises(CommandError):
            extraire(source, dossier, taille_max=100)
