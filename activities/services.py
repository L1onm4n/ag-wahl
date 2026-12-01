"""Fachlogik der AG-Wahl: Wählen, Zurückziehen, Entfernen, Rückgängig machen.

Alle Regeln stehen hier und nicht in den Ansichten, damit sie an einer Stelle
gelten und sich testen lassen. Verstöße melden sie als RuleViolation mit einer
Nachricht, die direkt dem Nutzer angezeigt werden kann.

Der Parameter "today" dient den Tests; im Betrieb gilt das heutige Datum.
"""

from dataclasses import dataclass

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from . import permissions
from .models import Activity, Enrollment


class RuleViolation(Exception):
    """Eine Regel der AG-Wahl wurde verletzt. str(error) ist für Nutzer gedacht."""


@dataclass(frozen=True)
class ChooseResult:
    enrollment: Enrollment
    # True, wenn die AG schon voll oder überfüllt war: Die Oberfläche soll dann
    # darauf hinweisen, dass der Schüler eventuell nicht zum Zug kommt.
    was_full: bool


def check_offer_allowed(by_user, school_year, today=None):
    """Lehrkräfte dürfen AGs nur im Angebotszeitraum anlegen, ändern und löschen."""
    today = today or timezone.localdate()
    if not permissions.is_teacher(by_user):
        raise RuleViolation("Nur Lehrkräfte können AGs anbieten.")
    if school_year is None:
        raise RuleViolation("Der Angebotszeitraum ist derzeit nicht geöffnet.")
    if not school_year.is_offer_period(today) and not permissions.ignores_periods(by_user):
        raise RuleViolation("Der Angebotszeitraum ist derzeit nicht geöffnet.")


def save_activity(activity, by_user, today=None):
    """Legt eine eigene AG an oder speichert Änderungen daran."""
    check_offer_allowed(by_user, activity.school_year, today)
    if activity.leader_id != by_user.pk:
        raise RuleViolation("Sie können nur Ihre eigenen AGs bearbeiten.")
    activity.save()


def delete_activity(activity, by_user, today=None):
    """Löscht eine eigene AG."""
    check_offer_allowed(by_user, activity.school_year, today)
    if activity.leader_id != by_user.pk:
        raise RuleViolation("Sie können nur Ihre eigenen AGs löschen.")
    activity.delete()


def available_activities(student, school_year):
    """AGs des Schuljahrs, die für die Jahrgangsstufe des Schülers ausgewiesen sind.

    Die Reihenfolge (nach Kategorie, dann Titel) kommt aus Activity.Meta.ordering.
    """
    profile = getattr(student, "profile", None)
    grade = profile.grade if profile else None
    if grade is None:
        return Activity.objects.none()
    return Activity.objects.filter(
        school_year=school_year, grade_from__lte=grade, grade_to__gte=grade
    ).select_related("category", "leader")


def choose(student, activity, today=None):
    """Ein Schüler wählt eine AG."""
    today = today or timezone.localdate()
    with transaction.atomic():
        # Sperrt den Benutzer, damit gleichzeitige Wahlen desselben Schülers
        # nacheinander geprüft werden und die Überschneidungsregel sicher gilt.
        student = get_user_model().objects.select_for_update().get(pk=student.pk)

        if not permissions.is_student(student):
            raise RuleViolation("Nur Schüler können AGs wählen.")

        year = activity.school_year
        if not year.is_vote_period(today):
            raise RuleViolation("Der Wahlzeitraum ist derzeit nicht geöffnet.")

        profile = getattr(student, "profile", None)
        grade = profile.grade if profile else None
        if grade is None:
            raise RuleViolation(
                "Ihre Jahrgangsstufe konnte nicht bestimmt werden. Bitte melden Sie sich bei der Schule."
            )
        if not activity.is_for_grade(grade):
            raise RuleViolation("Diese AG ist nicht für Ihre Jahrgangsstufe ausgewiesen.")

        if Enrollment.objects.filter(student=student, activity=activity).exists():
            raise RuleViolation("Sie haben diese AG bereits gewählt.")

        # Gegen alle Wahlen des Schuljahrs prüfen, unabhängig vom Status.
        for other in Activity.objects.filter(school_year=year, enrollments__student=student):
            if activity.overlaps(other):
                raise RuleViolation(
                    f"Diese AG überschneidet sich zeitlich mit „{other.title}“, die Sie schon gewählt haben."
                )

        was_full = activity.is_full()
        enrollment = Enrollment.objects.create(
            student=student, activity=activity, class_name=profile.school_class
        )
    return ChooseResult(enrollment=enrollment, was_full=was_full)


def withdraw(student, activity, today=None):
    """Ein Schüler zieht seine Wahl zurück (nur im Wahlzeitraum). Die Wahl wird gelöscht."""
    today = today or timezone.localdate()
    if not activity.school_year.is_vote_period(today):
        raise RuleViolation("Wahlen können nur im Wahlzeitraum zurückgezogen werden.")
    deleted, _ = Enrollment.objects.filter(student=student, activity=activity).delete()
    if not deleted:
        raise RuleViolation("Sie haben diese AG nicht gewählt.")


def remove(enrollment, by_user, today=None):
    """Eine Lehrkraft oder ein Administrator entfernt einen Schüler aus einer AG."""
    _change_status(enrollment, by_user, Enrollment.Status.REMOVED, today)


def restore(enrollment, by_user, today=None):
    """Macht das Entfernen rückgängig."""
    _change_status(enrollment, by_user, Enrollment.Status.CHOSEN, today)


def _change_status(enrollment, by_user, new_status, today):
    today = today or timezone.localdate()
    activity = enrollment.activity
    if not activity.school_year.is_vote_over(today) and not permissions.ignores_periods(by_user):
        raise RuleViolation("Das ist erst nach dem Ende des Wahlzeitraums möglich.")
    if not (permissions.is_admin(by_user) or activity.leader_id == by_user.pk):
        raise RuleViolation("Dazu fehlt Ihnen die Berechtigung.")
    enrollment.status = new_status
    enrollment.save(update_fields=["status"])
