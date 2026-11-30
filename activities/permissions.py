"""Rollenprüfungen anhand der Django-Gruppen.

Schüler und Lehrer setzt das Keycloak-Backend bei jedem Login. Die Zusatzrolle
"Administrator" ist eine reine Django-Gruppe (accounts.roles.ADMIN_GROUP_NAME).
"""

from accounts import roles


def _in_group(user, group_name):
    return user.groups.filter(name=group_name).exists()


def is_student(user):
    return _in_group(user, roles.DJANGO_GROUP_NAMES[roles.ROLE_STUDENT])


def is_teacher(user):
    return _in_group(user, roles.DJANGO_GROUP_NAMES[roles.ROLE_TEACHER])


def ignores_periods(user):
    """Vorführrolle: Angebots- und Wahlzeitraum gelten nicht."""
    return user.is_authenticated and _in_group(user, roles.PRESENTER_GROUP_NAME)


def is_admin(user):
    """Administrator: Mitglied der Zusatzgruppe oder Superuser."""
    return user.is_superuser or _in_group(user, roles.ADMIN_GROUP_NAME)
