"""Macht eine Lehrkraft zum AG-Administrator.

    python manage.py ag_admin oeg1234          # Rechte geben
    python manage.py ag_admin oeg1234 --vorfuehrung  # zusätzlich ohne Zeiträume
    python manage.py ag_admin oeg1234 --remove # Rechte wieder entziehen

Der Benutzer muss sich vorher einmal über Keycloak angemeldet haben.
"""

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand, CommandError

from accounts import roles
from activities import permissions

# Was Administratoren im Django-Admin pflegen dürfen.
ADMIN_MODELS = ["schoolyear", "category", "activity", "enrollment"]


def admin_group():
    group, _ = Group.objects.get_or_create(name=roles.ADMIN_GROUP_NAME)
    group.permissions.set(
        Permission.objects.filter(content_type__app_label="activities", content_type__model__in=ADMIN_MODELS)
    )
    return group


class Command(BaseCommand):
    help = "Macht eine Lehrkraft zum AG-Administrator (oder entzieht die Rechte)."

    def add_arguments(self, parser):
        parser.add_argument("username", help="Benutzername aus Keycloak, z. B. oeg1234")
        parser.add_argument("--remove", action="store_true", help="Rechte entziehen")
        parser.add_argument(
            "--vorfuehrung", action="store_true",
            help="Zusätzlich Vorführrolle: Angebots- und Wahlzeitraum gelten nicht",
        )

    def handle(self, username, remove, vorfuehrung, **options):
        try:
            user = get_user_model().objects.get(username__iexact=username)
        except get_user_model().DoesNotExist:
            raise CommandError(f"{username} gibt es noch nicht. Bitte erst einmal über Keycloak anmelden.")
        group = admin_group()
        presenter, _ = Group.objects.get_or_create(name=roles.PRESENTER_GROUP_NAME)
        if remove:
            user.groups.remove(group, presenter)
            user.is_staff = False
            user.save(update_fields=["is_staff"])
            self.stdout.write(self.style.SUCCESS(f"{user.username} ist kein AG-Administrator mehr."))
            return
        if not permissions.is_teacher(user):
            raise CommandError(f"{user.username} ist keine Lehrkraft. Administratoren müssen Lehrkräfte sein.")
        user.groups.add(group)
        user.is_staff = True  # Zugang zum Django-Admin unter /admin/
        user.save(update_fields=["is_staff"])
        self.stdout.write(self.style.SUCCESS(f"{user.username} ist jetzt AG-Administrator."))
        if vorfuehrung:
            user.groups.add(presenter)
            self.stdout.write(self.style.SUCCESS("Vorführrolle: Die Zeiträume gelten für diese Person nicht."))
