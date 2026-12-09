from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import User
from apps.roles.models import RoleCode
from apps.roles.services import grant_role


class Command(BaseCommand):
    help = "Grant the ADMIN role to an existing user. The user must register on the site first."

    def add_arguments(self, parser):
        parser.add_argument("email")

    def handle(self, *args, **options):
        user = User.objects.filter(email__iexact=options["email"]).first()
        if user is None:
            raise CommandError("Пользователь с таким email не найден. Сначала зарегистрируйтесь на сайте.")
        grant_role(user=user, code=RoleCode.ADMIN, granted_by=None)
        self.stdout.write(f"Роль администратора выдана: {user.email}")
