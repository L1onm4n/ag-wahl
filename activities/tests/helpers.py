"""Gemeinsame Hilfen für die Django-Tests der AG-Wahl."""

from datetime import date, time

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase

from accounts import roles
from accounts.models import Profile
from activities.models import Activity, Category, SchoolYear

User = get_user_model()

# Schuljahr 2027/28: Angebot 1.-31.8., Wahl 1.-14.9.
OFFER_DAY = date(2027, 8, 20)
VOTE_DAY = date(2027, 9, 5)
AFTER_VOTE = date(2027, 9, 20)


def make_user(username, role=None, grade=None, admin=False):
    """Legt einen Benutzer mit Rollengruppe und Profil an (wie nach einem Keycloak-Login)."""
    user = User.objects.create_user(username=username)
    if role:
        group, _ = Group.objects.get_or_create(name=roles.DJANGO_GROUP_NAMES[role])
        user.groups.add(group)
    if admin:
        group, _ = Group.objects.get_or_create(name=roles.ADMIN_GROUP_NAME)
        user.groups.add(group)
    Profile.objects.create(user=user, school_class=f"{grade}a" if grade else "", grade=grade)
    return user


class ActivityTestCase(TestCase):
    """Grundausstattung: ein Schuljahr, eine Kategorie, Lehrkräfte, Admin und ein Schüler (Stufe 6)."""

    def setUp(self):
        self.year = SchoolYear.objects.create(
            name="2027/28",
            offer_start=date(2027, 8, 1),
            offer_end=date(2027, 8, 31),
            vote_start=date(2027, 9, 1),
            vote_end=date(2027, 9, 14),
        )
        self.category = Category.objects.create(name="Sport", position=1)
        self.teacher = make_user("lehrer1", roles.ROLE_TEACHER)
        self.other_teacher = make_user("lehrer2", roles.ROLE_TEACHER)
        self.admin = make_user("admin1", roles.ROLE_TEACHER, admin=True)
        self.student = make_user("schueler1", roles.ROLE_STUDENT, grade=6)

    def make_activity(self, **overrides):
        values = dict(
            school_year=self.year,
            leader=self.teacher,
            category=self.category,
            title="Fußball",
            description="Training und kleine Turniere",
            location="Sporthalle",
            grade_from=5,
            grade_to=7,
            weekday=Activity.Weekday.MONDAY,
            start_time=time(14, 15),
            end_time=time(15, 50),
        )
        values.update(overrides)
        return Activity.objects.create(**values)
