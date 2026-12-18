"""Étend l'index FTS5 des notices aux compléments de titre 2 et 3."""
from django.db import migrations

TABLE_FTS = "catalogue_notice_fts"

SUPPRIMER_TRIGGERS = tuple(
    f"DROP TRIGGER IF EXISTS {TABLE_FTS}_{suffix};"
    for suffix in ("ai", "ad", "au")
) + (f"DROP TABLE IF EXISTS {TABLE_FTS};",)

CREER_TABLE = f"""
CREATE VIRTUAL TABLE {TABLE_FTS} USING fts5(
    titre,
    titre_complement,
    titre_complement_2,
    titre_complement_3,
    code,
    content='catalogue_notice',
    content_rowid='id',
    tokenize='unicode61 remove_diacritics 2'
)
"""

CREER_TRIGGER_INSERTION = f"""
CREATE TRIGGER {TABLE_FTS}_ai AFTER INSERT ON catalogue_notice
BEGIN
    INSERT INTO {TABLE_FTS}(
        rowid, titre, titre_complement, titre_complement_2,
        titre_complement_3, code
    )
    VALUES (
        new.id, new.titre, new.titre_complement, new.titre_complement_2,
        new.titre_complement_3, new.code
    );
END
"""

CREER_TRIGGER_SUPPRESSION = f"""
CREATE TRIGGER {TABLE_FTS}_ad AFTER DELETE ON catalogue_notice
BEGIN
    INSERT INTO {TABLE_FTS}(
        {TABLE_FTS}, rowid, titre, titre_complement, titre_complement_2,
        titre_complement_3, code
    )
    VALUES (
        'delete', old.id, old.titre, old.titre_complement,
        old.titre_complement_2, old.titre_complement_3, old.code
    );
END
"""

CREER_TRIGGER_MODIFICATION = f"""
CREATE TRIGGER {TABLE_FTS}_au
AFTER UPDATE OF titre, titre_complement, titre_complement_2,
                titre_complement_3, code ON catalogue_notice
BEGIN
    INSERT INTO {TABLE_FTS}(
        {TABLE_FTS}, rowid, titre, titre_complement, titre_complement_2,
        titre_complement_3, code
    )
    VALUES (
        'delete', old.id, old.titre, old.titre_complement,
        old.titre_complement_2, old.titre_complement_3, old.code
    );
    INSERT INTO {TABLE_FTS}(
        rowid, titre, titre_complement, titre_complement_2,
        titre_complement_3, code
    )
    VALUES (
        new.id, new.titre, new.titre_complement, new.titre_complement_2,
        new.titre_complement_3, new.code
    );
END
"""

ANCIENNE_TABLE = f"""
CREATE VIRTUAL TABLE {TABLE_FTS} USING fts5(
    titre,
    titre_complement,
    code,
    content='catalogue_notice',
    content_rowid='id',
    tokenize='unicode61 remove_diacritics 2'
)
"""

ANCIEN_TRIGGER_INSERTION = f"""
CREATE TRIGGER {TABLE_FTS}_ai AFTER INSERT ON catalogue_notice
BEGIN
    INSERT INTO {TABLE_FTS}(rowid, titre, titre_complement, code)
    VALUES (new.id, new.titre, new.titre_complement, new.code);
END
"""

ANCIEN_TRIGGER_SUPPRESSION = f"""
CREATE TRIGGER {TABLE_FTS}_ad AFTER DELETE ON catalogue_notice
BEGIN
    INSERT INTO {TABLE_FTS}({TABLE_FTS}, rowid, titre, titre_complement, code)
    VALUES ('delete', old.id, old.titre, old.titre_complement, old.code);
END
"""

ANCIEN_TRIGGER_MODIFICATION = f"""
CREATE TRIGGER {TABLE_FTS}_au
AFTER UPDATE OF titre, titre_complement, code ON catalogue_notice
BEGIN
    INSERT INTO {TABLE_FTS}({TABLE_FTS}, rowid, titre, titre_complement, code)
    VALUES ('delete', old.id, old.titre, old.titre_complement, old.code);
    INSERT INTO {TABLE_FTS}(rowid, titre, titre_complement, code)
    VALUES (new.id, new.titre, new.titre_complement, new.code);
END
"""


def _recreer_index(apps, schema_editor, table, triggers):
    if schema_editor.connection.vendor != "sqlite":
        return
    with schema_editor.connection.cursor() as cursor:
        for suppression in SUPPRIMER_TRIGGERS:
            cursor.execute(suppression)
        cursor.execute(table)
        for trigger in triggers:
            cursor.execute(trigger)
        cursor.execute(f"INSERT INTO {TABLE_FTS}({TABLE_FTS}) VALUES('rebuild')")


def etendre_index(apps, schema_editor):
    _recreer_index(
        apps,
        schema_editor,
        CREER_TABLE,
        (
            CREER_TRIGGER_INSERTION,
            CREER_TRIGGER_SUPPRESSION,
            CREER_TRIGGER_MODIFICATION,
        ),
    )


def reduire_index(apps, schema_editor):
    _recreer_index(
        apps,
        schema_editor,
        ANCIENNE_TABLE,
        (
            ANCIEN_TRIGGER_INSERTION,
            ANCIEN_TRIGGER_SUPPRESSION,
            ANCIEN_TRIGGER_MODIFICATION,
        ),
    )


class Migration(migrations.Migration):
    dependencies = [
        ("catalogue", "0005_relations_pmb"),
    ]

    operations = [
        migrations.RunPython(etendre_index, reduire_index),
    ]
