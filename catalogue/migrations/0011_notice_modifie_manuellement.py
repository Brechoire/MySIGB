from django.db import migrations, models

TABLE_FTS = "catalogue_notice_fts"

CREER_TRIGGER_INSERTION = f"""
CREATE TRIGGER IF NOT EXISTS {TABLE_FTS}_ai AFTER INSERT ON catalogue_notice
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
CREATE TRIGGER IF NOT EXISTS {TABLE_FTS}_ad AFTER DELETE ON catalogue_notice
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
CREATE TRIGGER IF NOT EXISTS {TABLE_FTS}_au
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


def recreer_triggers_fts(apps, schema_editor):
    """Restaure les triggers FTS supprimés par la reconstruction SQLite."""
    if schema_editor.connection.vendor != "sqlite":
        return
    with schema_editor.connection.cursor() as cursor:
        for suffixe in ("ai", "ad", "au"):
            cursor.execute(f"DROP TRIGGER IF EXISTS {TABLE_FTS}_{suffixe}")
        cursor.execute(CREER_TRIGGER_INSERTION)
        cursor.execute(CREER_TRIGGER_SUPPRESSION)
        cursor.execute(CREER_TRIGGER_MODIFICATION)
        cursor.execute(f"INSERT INTO {TABLE_FTS}({TABLE_FTS}) VALUES('rebuild')")


class Migration(migrations.Migration):

    dependencies = [
        ("catalogue", "0010_notice_couverture_notice_couverture_url"),
    ]

    operations = [
        migrations.AddField(
            model_name="notice",
            name="modifie_manuellement",
            field=models.BooleanField(
                default=False,
                help_text=(
                    "Vrai après une modification dans MySIGB : l'import PMB "
                    "ne remplace plus cette notice."
                ),
                verbose_name="modifiée manuellement",
            ),
        ),
        migrations.RunPython(recreer_triggers_fts, recreer_triggers_fts),
    ]
