from django.apps import AppConfig
from django.db.models.signals import post_migrate


def seed_roles(sender, using="default", **kwargs):
    """Create the fixed role catalogue after every migrate. Idempotent."""
    from apps.roles.models import Role, RoleCode

    names = dict(RoleCode.choices)
    for code in RoleCode.values:
        Role.objects.using(using).get_or_create(code=code, defaults={"name": names[code]})


class RolesConfig(AppConfig):
    name = "apps.roles"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self):
        post_migrate.connect(seed_roles, sender=self)
