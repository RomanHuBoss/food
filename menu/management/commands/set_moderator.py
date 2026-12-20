from django.contrib.auth.models import Permission, User
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Дать или отозвать право модерировать отзывы у существующего пользователя"

    def add_arguments(self, parser):
        parser.add_argument("username")
        parser.add_argument("--revoke", action="store_true")

    def handle(self, *args, **opts):
        try:
            account = User.objects.get(username=opts["username"])
        except User.DoesNotExist as exc:
            raise CommandError("Пользователь не найден") from exc
        permission = Permission.objects.get(content_type__app_label="menu", codename="moderate_review")
        if opts["revoke"]:
            account.user_permissions.remove(permission)
        else:
            account.user_permissions.add(permission)
        self.stdout.write("Права модерации обновлены")
