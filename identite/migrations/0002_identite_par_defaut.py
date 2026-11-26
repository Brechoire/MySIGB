from django.db import migrations


def creer_identite(apps, schema_editor):
    IdentiteReseau = apps.get_model("identite", "IdentiteReseau")
    IdentiteReseau.objects.get_or_create(pk=1)


class Migration(migrations.Migration):
    dependencies = [("identite", "0001_initial")]

    operations = [
        migrations.RunPython(creer_identite, migrations.RunPython.noop),
    ]
