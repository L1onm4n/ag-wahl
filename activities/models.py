"""Datenmodell der AG-Wahl.

Zusammenhang: Ein Schuljahr (mit Angebots- und Wahlzeitraum) enthält AGs. Jede AG
gehört zu einer Kategorie und wird von genau einer Lehrkraft geleitet. Schüler
wählen AGs; jede Wahl ist ein Enrollment mit einem Status.
"""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.utils import timezone

from . import permissions, photos, rules


class SchoolYear(models.Model):
    """Ein Schuljahr mit Angebots- und Wahlzeitraum (Daten ohne Uhrzeit, einschließlich)."""

    name = models.CharField("Name", max_length=20, unique=True, help_text="z. B. 2027/28")
    offer_start = models.DateField("Angebot: Beginn")
    offer_end = models.DateField("Angebot: Ende")
    vote_start = models.DateField("Wahl: Beginn")
    vote_end = models.DateField("Wahl: Ende")

    class Meta:
        verbose_name = "Schuljahr"
        verbose_name_plural = "Schuljahre"
        ordering = ["-vote_start"]
        constraints = [
            models.CheckConstraint(
                condition=Q(offer_start__lte=F("offer_end")),
                name="activities_schoolyear_offer_period_valid",
            ),
            models.CheckConstraint(
                condition=Q(vote_start__lte=F("vote_end")),
                name="activities_schoolyear_vote_period_valid",
            ),
            models.CheckConstraint(
                condition=Q(offer_end__lt=F("vote_start")),
                name="activities_schoolyear_periods_not_overlapping",
            ),
        ]

    def __str__(self):
        return self.name

    def clean(self):
        dates = (self.offer_start, self.offer_end, self.vote_start, self.vote_end)
        if any(d is None for d in dates):
            return  # fehlende Felder meldet bereits die Formularprüfung
        errors = rules.period_errors(*dates)
        if errors:
            raise ValidationError(errors)

    def is_offer_period(self, day=None):
        day = day or timezone.localdate()
        return self.offer_start <= day <= self.offer_end

    def is_vote_period(self, day=None):
        day = day or timezone.localdate()
        return self.vote_start <= day <= self.vote_end

    def is_vote_over(self, day=None):
        day = day or timezone.localdate()
        return day > self.vote_end


class Category(models.Model):
    """Vordefinierte Kategorie (z. B. Sport, MINT), von Administratoren gepflegt."""

    name = models.CharField("Name", max_length=50, unique=True)
    position = models.PositiveSmallIntegerField(
        "Reihenfolge", default=0, help_text="Kleinere Zahlen erscheinen in der Wahlansicht zuerst."
    )

    class Meta:
        verbose_name = "Kategorie"
        verbose_name_plural = "Kategorien"
        ordering = ["position", "name"]

    def __str__(self):
        return self.name


class Activity(models.Model):
    """Eine AG in einem Schuljahr."""

    class Weekday(models.IntegerChoices):
        MONDAY = 0, "Montag"
        TUESDAY = 1, "Dienstag"
        WEDNESDAY = 2, "Mittwoch"
        THURSDAY = 3, "Donnerstag"
        FRIDAY = 4, "Freitag"

    school_year = models.ForeignKey(
        SchoolYear, on_delete=models.CASCADE, related_name="activities", verbose_name="Schuljahr"
    )
    # PROTECT: Eine Lehrkraft, die noch AGs leitet, lässt sich nicht löschen.
    leader = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="led_activities",
        verbose_name="Leitung",
    )
    category = models.ForeignKey(
        Category, on_delete=models.PROTECT, related_name="activities", verbose_name="Kategorie"
    )
    title = models.CharField("Titel", max_length=120)
    description = models.TextField("Beschreibung")
    location = models.CharField("Ort", max_length=60, help_text="z. B. Raum A210")
    note = models.CharField(
        "Hinweis", max_length=300, blank=True, help_text='z. B. "Die AG findet nur alle 14 Tage statt."'
    )
    photo = models.ImageField("Foto", upload_to="activity_photos/", blank=True)

    grade_from = models.PositiveSmallIntegerField("Jahrgangsstufe von")
    grade_to = models.PositiveSmallIntegerField("Jahrgangsstufe bis")
    max_participants = models.PositiveIntegerField(
        "Höchstzahl der Teilnehmer", null=True, blank=True, help_text="Leer = unbegrenzt"
    )

    weekday = models.PositiveSmallIntegerField("Wochentag", choices=Weekday.choices)
    start_time = models.TimeField("Beginn")
    end_time = models.TimeField("Ende")

    class Meta:
        verbose_name = "AG"
        verbose_name_plural = "AGs"
        # Die Wahlansicht zeigt die AGs nach Kategorien sortiert.
        ordering = ["category__position", "category__name", "title"]
        constraints = [
            models.CheckConstraint(
                condition=Q(grade_from__lte=F("grade_to")),
                name="activities_activity_grades_valid",
            ),
            models.CheckConstraint(
                condition=Q(start_time__lt=F("end_time")),
                name="activities_activity_times_valid",
            ),
            models.CheckConstraint(
                condition=Q(max_participants__isnull=True) | Q(max_participants__gt=0),
                name="activities_activity_max_participants_positive",
            ),
        ]

    def __str__(self):
        return f"{self.title} ({self.school_year})"

    def clean(self):
        errors = {}
        if (
            self.grade_from is not None
            and self.grade_to is not None
            and self.grade_from > self.grade_to
        ):
            errors["grade_to"] = "Die letzte Stufe darf nicht kleiner sein als die erste."
        if self.start_time and self.end_time and self.start_time >= self.end_time:
            errors["end_time"] = "Das Ende muss nach dem Beginn liegen."
        if self.max_participants is not None and self.max_participants < 1:
            errors["max_participants"] = "Die Höchstzahl muss größer als 0 sein (oder leer bleiben)."
        if self.leader_id and not permissions.is_teacher(self.leader):
            errors["leader"] = "Die Leitung muss eine Lehrkraft sein."
        if self._has_new_photo():
            try:
                photos.check_readable(self.photo.file)
            except (OSError, SyntaxError, ValueError):
                errors["photo"] = "Das Foto ließ sich nicht lesen. Bitte wählen Sie eine andere Datei."
        if errors:
            raise ValidationError(errors)

    def _has_new_photo(self):
        """Wurde ein Foto gesetzt, das noch nicht gespeichert ist?"""
        return bool(self.photo) and not self.photo._committed

    def save(self, *args, **kwargs):
        # Hier statt im Formular, damit auch Uploads über den Django-Admin bereinigt werden.
        if self._has_new_photo():
            self.photo = photos.prepare_photo(self.photo.file, self.photo.name)
        super().save(*args, **kwargs)

    def overlaps(self, other):
        """Überschneidet sich diese AG zeitlich mit einer anderen?"""
        return rules.times_overlap(
            self.weekday, self.start_time, self.end_time,
            other.weekday, other.start_time, other.end_time,
        )

    def is_for_grade(self, grade):
        return rules.grade_in_range(grade, self.grade_from, self.grade_to)

    def active_count(self):
        """Anzahl der Wahlen, die zählen (vom Lehrer entfernte nicht)."""
        return self.enrollments.filter(status=Enrollment.Status.CHOSEN).count()

    def is_full(self):
        return rules.is_full(self.active_count(), self.max_participants)


class Enrollment(models.Model):
    """Die Wahl einer AG durch einen Schüler."""

    class Status(models.TextChoices):
        CHOSEN = "chosen", "gewählt"
        REMOVED = "removed", "vom Lehrer entfernt"

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="enrollments",
        verbose_name="Schüler",
    )
    activity = models.ForeignKey(
        Activity, on_delete=models.CASCADE, related_name="enrollments", verbose_name="AG"
    )
    status = models.CharField(
        "Status", max_length=10, choices=Status.choices, default=Status.CHOSEN
    )
    # Kopie der Klasse zum Zeitpunkt der Wahl: Das Profil ändert sich mit jedem
    # Schuljahr, Belegungslisten und Archiv sollen aber die damalige Klasse zeigen.
    class_name = models.CharField("Klasse zum Zeitpunkt der Wahl", max_length=20, blank=True)

    class Meta:
        verbose_name = "Wahl"
        verbose_name_plural = "Wahlen"
        constraints = [
            models.UniqueConstraint(
                fields=["student", "activity"],
                name="activities_enrollment_unique_student_activity",
            ),
        ]

    def __str__(self):
        return f"{self.student} -> {self.activity} ({self.get_status_display()})"


@receiver(post_delete, sender=Activity)
def delete_photo_file(sender, instance, **kwargs):
    """Löscht die Fotodatei, wenn die AG (auch über ein Schuljahr) gelöscht wird."""
    if instance.photo:
        instance.photo.delete(save=False)
