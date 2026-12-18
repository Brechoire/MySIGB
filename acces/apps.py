from django.apps import AppConfig
from django.db.models.signals import post_migrate


def _synchroniser_apres_migration(sender, **kwargs):
    """Crée les permissions de pages après chaque migration."""
    from .services import synchroniser_pages

    synchroniser_pages()


class AccesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "acces"
    verbose_name = "Accès"

    def ready(self):
        post_migrate.connect(
            _synchroniser_apres_migration,
            sender=self,
            dispatch_uid="acces.synchroniser_apres_migration",
        )
        from . import checks  # noqa: F401
