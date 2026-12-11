"""Index plein texte FTS5 des notices (SQLite).

Table à contenu externe : les colonnes indexées restent dans
``catalogue_notice``, l'index ne stocke que les tokens. Les triggers
maintiennent l'index lors des écritures ORM (admin, tests) ou de l'import.
"""
from django.db import migrations

TABLE_FTS = "catalogue_notice_fts"

CREER_TABLE = f"""
CREATE VIRTUAL TABLE {TABLE_FTS} USING fts5(
    titre,
    titre_complement,
    code,
    content='catalogue_notice',
    content_rowid='id',
    tokenize='unicode61 remove_diacritics 2'
)
"""

CREER_TRIGGER_INSERTION = f"""
CREATE TRIGGER {TABLE_FTS}_ai AFTER INSERT ON catalogue_notice
BEGIN
    INSERT INTO {TABLE_FTS}(rowid, titre, titre_complement, code)
    VALUES (new.id, new.titre, new.titre_complement, new.code);
END
"""

CREER_TRIGGER_SUPPRESSION = f"""
CREATE TRIGGER {TABLE_FTS}_ad AFTER DELETE ON catalogue_notice
BEGIN
    INSERT INTO {TABLE_FTS}({TABLE_FTS}, rowid, titre, titre_complement, code)
    VALUES ('delete', old.id, old.titre, old.titre_complement, old.code);
END
"""

CREER_TRIGGER_MODIFICATION = f"""
CREATE TRIGGER {TABLE_FTS}_au
AFTER UPDATE OF titre, titre_complement, code ON catalogue_notice
BEGIN
    INSERT INTO {TABLE_FTS}({TABLE_FTS}, rowid, titre, titre_complement, code)
    VALUES ('delete', old.id, old.titre, old.titre_complement, old.code);
    INSERT INTO {TABLE_FTS}(rowid, titre, titre_complement, code)
    VALUES (new.id, new.titre, new.titre_complement, new.code);
END
"""


def creer_index_fts(apps, schema_editor):
    if schema_editor.connection.vendor != "sqlite":
        return
    with schema_editor.connection.cursor() as cursor:
        cursor.execute(CREER_TABLE)
        cursor.execute(CREER_TRIGGER_INSERTION)
        cursor.execute(CREER_TRIGGER_SUPPRESSION)
        cursor.execute(CREER_TRIGGER_MODIFICATION)
        cursor.execute(
            f"INSERT INTO {TABLE_FTS}({TABLE_FTS}) VALUES('rebuild')"
        )


def supprimer_index_fts(apps, schema_editor):
    if schema_editor.connection.vendor != "sqlite":
        return
    with schema_editor.connection.cursor() as cursor:
        cursor.execute(f"DROP TRIGGER IF EXISTS {TABLE_FTS}_au")
        cursor.execute(f"DROP TRIGGER IF EXISTS {TABLE_FTS}_ad")
        cursor.execute(f"DROP TRIGGER IF EXISTS {TABLE_FTS}_ai")
        cursor.execute(f"DROP TABLE IF EXISTS {TABLE_FTS}")


class Migration(migrations.Migration):
    dependencies = [
        ("catalogue", "0002_alter_bulletin_code_barres"),
    ]

    operations = [
        migrations.RunPython(creer_index_fts, supprimer_index_fts),
    ]
