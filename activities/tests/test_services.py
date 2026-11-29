"""Django-Tests der Wahlregeln. Ausführen mit:  python manage.py test activities"""

from datetime import time

from accounts import roles
from activities import services
from activities.models import Activity, Enrollment

from .helpers import AFTER_VOTE, OFFER_DAY, VOTE_DAY, ActivityTestCase, make_user


class ChooseTests(ActivityTestCase):
    def test_choose_stores_enrollment_with_class_snapshot(self):
        activity = self.make_activity()
        result = services.choose(self.student, activity, today=VOTE_DAY)
        self.assertEqual(result.enrollment.status, Enrollment.Status.CHOSEN)
        self.assertEqual(result.enrollment.class_name, "6a")
        self.assertFalse(result.was_full)

    def test_snapshot_survives_a_later_class_change(self):
        activity = self.make_activity()
        result = services.choose(self.student, activity, today=VOTE_DAY)
        self.student.profile.school_class = "7a"
        self.student.profile.grade = 7
        self.student.profile.save()
        result.enrollment.refresh_from_db()
        self.assertEqual(result.enrollment.class_name, "6a")

    def test_not_allowed_outside_vote_period(self):
        activity = self.make_activity()
        for day in (OFFER_DAY, AFTER_VOTE):
            with self.assertRaises(services.RuleViolation):
                services.choose(self.student, activity, today=day)
        self.assertEqual(Enrollment.objects.count(), 0)

    def test_only_students_can_choose(self):
        activity = self.make_activity()
        with self.assertRaises(services.RuleViolation):
            services.choose(self.teacher, activity, today=VOTE_DAY)

    def test_grade_must_fit(self):
        activity = self.make_activity(grade_from=8, grade_to=9)
        with self.assertRaises(services.RuleViolation):
            services.choose(self.student, activity, today=VOTE_DAY)

    def test_unknown_grade_cannot_choose(self):
        activity = self.make_activity()
        nobody = make_user("schueler_ohne_stufe", roles.ROLE_STUDENT, grade=None)
        with self.assertRaises(services.RuleViolation):
            services.choose(nobody, activity, today=VOTE_DAY)

    def test_cannot_choose_twice(self):
        activity = self.make_activity()
        services.choose(self.student, activity, today=VOTE_DAY)
        with self.assertRaises(services.RuleViolation):
            services.choose(self.student, activity, today=VOTE_DAY)

    def test_overlapping_activities_are_rejected(self):
        first = self.make_activity(title="Fußball")
        second = self.make_activity(title="Schach", start_time=time(15, 0), end_time=time(16, 30))
        services.choose(self.student, first, today=VOTE_DAY)
        with self.assertRaises(services.RuleViolation):
            services.choose(self.student, second, today=VOTE_DAY)

    def test_adjacent_and_other_day_are_fine(self):
        first = self.make_activity(title="Fußball")
        adjacent = self.make_activity(title="Schach", start_time=time(15, 50), end_time=time(17, 0))
        other_day = self.make_activity(title="Chor", weekday=Activity.Weekday.TUESDAY)
        for activity in (first, adjacent, other_day):
            services.choose(self.student, activity, today=VOTE_DAY)
        self.assertEqual(Enrollment.objects.filter(student=self.student).count(), 3)

    def test_choosing_a_full_activity_works_but_warns(self):
        activity = self.make_activity(max_participants=1)
        first_student = make_user("schueler2", roles.ROLE_STUDENT, grade=6)
        first = services.choose(first_student, activity, today=VOTE_DAY)
        second = services.choose(self.student, activity, today=VOTE_DAY)
        self.assertFalse(first.was_full)
        self.assertTrue(second.was_full)
        self.assertEqual(activity.enrollments.count(), 2)

    def test_available_activities_follow_the_grade_and_category_order(self):
        sport = self.make_activity(title="Zumba")
        from activities.models import Category

        mint = Category.objects.create(name="MINT", position=0)
        robotics = self.make_activity(title="Robotik", category=mint)
        self.make_activity(title="Oberstufenchor", grade_from=10, grade_to=12)
        found = list(services.available_activities(self.student, self.year))
        self.assertEqual(found, [robotics, sport])  # MINT (Position 0) vor Sport (Position 1)


class WithdrawTests(ActivityTestCase):
    def test_withdraw_deletes_the_choice(self):
        activity = self.make_activity()
        services.choose(self.student, activity, today=VOTE_DAY)
        services.withdraw(self.student, activity, today=VOTE_DAY)
        self.assertEqual(Enrollment.objects.count(), 0)

    def test_withdraw_only_in_vote_period(self):
        activity = self.make_activity()
        services.choose(self.student, activity, today=VOTE_DAY)
        with self.assertRaises(services.RuleViolation):
            services.withdraw(self.student, activity, today=AFTER_VOTE)
        self.assertEqual(Enrollment.objects.count(), 1)

    def test_withdraw_without_choice_fails(self):
        activity = self.make_activity()
        with self.assertRaises(services.RuleViolation):
            services.withdraw(self.student, activity, today=VOTE_DAY)

    def test_choose_again_after_withdraw(self):
        activity = self.make_activity()
        services.choose(self.student, activity, today=VOTE_DAY)
        services.withdraw(self.student, activity, today=VOTE_DAY)
        services.choose(self.student, activity, today=VOTE_DAY)
        self.assertEqual(Enrollment.objects.count(), 1)


class RemoveRestoreTests(ActivityTestCase):
    def setUp(self):
        super().setUp()
        self.activity = self.make_activity(max_participants=1)
        self.enrollment = services.choose(self.student, self.activity, today=VOTE_DAY).enrollment

    def test_not_before_the_vote_has_ended(self):
        with self.assertRaises(services.RuleViolation):
            services.remove(self.enrollment, self.teacher, today=VOTE_DAY)

    def test_leader_can_remove_and_restore(self):
        services.remove(self.enrollment, self.teacher, today=AFTER_VOTE)
        self.enrollment.refresh_from_db()
        self.assertEqual(self.enrollment.status, Enrollment.Status.REMOVED)
        services.restore(self.enrollment, self.teacher, today=AFTER_VOTE)
        self.enrollment.refresh_from_db()
        self.assertEqual(self.enrollment.status, Enrollment.Status.CHOSEN)

    def test_admin_can_remove(self):
        services.remove(self.enrollment, self.admin, today=AFTER_VOTE)
        self.enrollment.refresh_from_db()
        self.assertEqual(self.enrollment.status, Enrollment.Status.REMOVED)

    def test_other_teacher_cannot_remove(self):
        with self.assertRaises(services.RuleViolation):
            services.remove(self.enrollment, self.other_teacher, today=AFTER_VOTE)

    def test_student_cannot_remove(self):
        with self.assertRaises(services.RuleViolation):
            services.remove(self.enrollment, self.student, today=AFTER_VOTE)

    def test_removed_students_do_not_count(self):
        second = make_user("schueler2", roles.ROLE_STUDENT, grade=6)
        services.choose(second, self.activity, today=VOTE_DAY)
        self.assertEqual(self.activity.active_count(), 2)
        self.assertTrue(self.activity.is_full())
        services.remove(self.enrollment, self.teacher, today=AFTER_VOTE)
        self.assertEqual(self.activity.active_count(), 1)
        self.assertTrue(self.activity.is_full())
        # Die Wahl bleibt gespeichert, nur mit anderem Status.
        self.assertEqual(self.activity.enrollments.count(), 2)
