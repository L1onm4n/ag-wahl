"""Django-Tests der Modelle und ihrer Prüfregeln. Ausführen mit:  python manage.py test activities"""

from datetime import date, time

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from accounts import roles
from activities.models import Activity, Category, Enrollment, SchoolYear

from .helpers import ActivityTestCase, make_user


class SchoolYearTests(ActivityTestCase):
    def test_overlapping_periods_fail_validation(self):
        year = SchoolYear(
            name="2028/29",
            offer_start=date(2028, 8, 1),
            offer_end=date(2028, 9, 5),
            vote_start=date(2028, 9, 1),
            vote_end=date(2028, 9, 14),
        )
        with self.assertRaises(ValidationError):
            year.full_clean()

    def test_overlapping_periods_are_rejected_by_the_database_too(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                SchoolYear.objects.create(
                    name="2028/29",
                    offer_start=date(2028, 8, 1),
                    offer_end=date(2028, 9, 5),
                    vote_start=date(2028, 9, 1),
                    vote_end=date(2028, 9, 14),
                )

    def test_period_helpers(self):
        self.assertTrue(self.year.is_offer_period(date(2027, 8, 15)))
        self.assertFalse(self.year.is_offer_period(date(2027, 9, 1)))
        self.assertTrue(self.year.is_vote_period(date(2027, 9, 1)))
        self.assertTrue(self.year.is_vote_period(date(2027, 9, 14)))
        self.assertFalse(self.year.is_vote_period(date(2027, 9, 15)))
        self.assertTrue(self.year.is_vote_over(date(2027, 9, 15)))
        self.assertFalse(self.year.is_vote_over(date(2027, 9, 14)))


class ActivityTests(ActivityTestCase):
    def build(self, **overrides):
        values = dict(
            school_year=self.year, leader=self.teacher, category=self.category,
            title="Chor", description="Singen", location="A210",
            grade_from=5, grade_to=7, weekday=0,
            start_time=time(14, 15), end_time=time(15, 50),
        )
        values.update(overrides)
        return Activity(**values)

    def test_valid_activity_passes(self):
        self.build().full_clean()

    def test_grades_must_be_ordered(self):
        with self.assertRaises(ValidationError):
            self.build(grade_from=8, grade_to=5).full_clean()

    def test_end_must_be_after_start(self):
        with self.assertRaises(ValidationError):
            self.build(start_time=time(16, 0), end_time=time(15, 0)).full_clean()

    def test_leader_must_be_a_teacher(self):
        with self.assertRaises(ValidationError):
            self.build(leader=self.student).full_clean()

    def test_max_participants_must_be_positive_or_empty(self):
        self.build(max_participants=None).full_clean()
        with self.assertRaises(ValidationError):
            self.build(max_participants=0).full_clean()

    def test_database_rejects_inverted_grades(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.make_activity(grade_from=8, grade_to=5)

    def test_default_order_is_by_category_position_then_title(self):
        mint = Category.objects.create(name="MINT", position=0)
        b = self.make_activity(title="B-AG")
        a = self.make_activity(title="A-AG")
        c = self.make_activity(title="Robotik", category=mint)
        self.assertEqual(list(Activity.objects.all()), [c, a, b])

    def test_a_leading_teacher_cannot_be_deleted(self):
        from django.db.models import ProtectedError

        self.make_activity()
        with self.assertRaises(ProtectedError):
            self.teacher.delete()


class EnrollmentTests(ActivityTestCase):
    def test_a_student_can_choose_an_activity_only_once(self):
        activity = self.make_activity()
        Enrollment.objects.create(student=self.student, activity=activity)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Enrollment.objects.create(student=self.student, activity=activity)

    def test_deleting_the_school_year_removes_activities_and_choices(self):
        activity = self.make_activity()
        Enrollment.objects.create(student=self.student, activity=activity)
        self.year.delete()
        self.assertEqual(Activity.objects.count(), 0)
        self.assertEqual(Enrollment.objects.count(), 0)

    def test_deleting_a_student_removes_his_choices(self):
        activity = self.make_activity()
        Enrollment.objects.create(student=self.student, activity=activity)
        other = make_user("schueler2", roles.ROLE_STUDENT, grade=6)
        Enrollment.objects.create(student=other, activity=activity)
        self.student.delete()
        self.assertEqual(Enrollment.objects.count(), 1)
