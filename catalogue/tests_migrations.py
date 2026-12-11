"""Tests des migrations du catalogue."""
import importlib

from django.db import migrations
from django.test import SimpleTestCase


class MigrationRelationsPmbTest(SimpleTestCase):
    def test_la_marche_arriere_reinstalle_les_triggers_fts(self):
        module = importlib.import_module("catalogue.migrations.0005_relations_pmb")
        operations = module.Migration.operations

        # En marche arrière, la première opération s'exécute en dernier :
        # elle doit recréer les triggers détruits par les reconstructions de
        # table SQLite des RemoveField.
        self.assertIsInstance(operations[0], migrations.RunPython)
        self.assertIs(operations[0].reverse_code, module.recreer_fts_sqlite)

        # En marche avant, la dernière opération recrée les triggers.
        self.assertIsInstance(operations[-1], migrations.RunPython)
        self.assertIs(operations[-1].code, module.recreer_fts_sqlite)
