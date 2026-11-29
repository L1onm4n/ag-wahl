"""Tests der Seiten: Rechte, Zeiträume und die wichtigsten Abläufe."""

from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

from accounts import roles
from activities.models import Activity, Enrollment

from .helpers import ActivityTestCase, make_user


class ViewTestCase(ActivityTestCase):
    def set_phase(self, phase):
        offsets = {
            "offer": (-5, 5, 10, 20),
            "vote": (-20, -10, -5, 5),
            "done": (-30, -20, -10, -1),
        }[phase]
        today = timezone.localdate()
        (self.year.offer_start, self.year.offer_end,
         self.year.vote_start, self.year.vote_end) = (today + timedelta(d) for d in offsets)
        self.year.save()

    def enroll(self, activity, student=None):
        return Enrollment.objects.create(
            activity=activity, student=student or self.student, class_name="6a"
        )

    def form_data(self, **overrides):
        data = dict(
            title="Schach", category=self.category.pk, description="Für alle",
            grade_from=5, grade_to=8, max_participants="", weekday=2,
            start_time="14:15", end_time="15:50", location="A210", note="",
        )
        data.update(overrides)
        return data


class AccessTests(ViewTestCase):
    def test_anonymous_home_offers_login(self):
        response = self.client.get(reverse("activities:home"))
        self.assertContains(response, "Mit Schulkonto anmelden")

    def test_anonymous_is_sent_to_login(self):
        for name in ("vote", "my_activities", "rosters"):
            response = self.client.get(reverse(f"activities:{name}"))
            self.assertEqual(response.status_code, 302, name)

    def test_roles_are_separated(self):
        self.client.force_login(self.student)
        for name in ("my_activities", "activity_create", "rosters", "rosters_print", "rosters_csv"):
            self.assertEqual(self.client.get(reverse(f"activities:{name}")).status_code, 403, name)
        self.client.force_login(self.teacher)
        self.assertEqual(self.client.get(reverse("activities:vote")).status_code, 403)

    def test_home_redirects_by_role(self):
        self.client.force_login(self.student)
        self.assertRedirects(self.client.get("/"), reverse("activities:vote"))
        self.client.force_login(self.teacher)
        self.assertRedirects(self.client.get("/"), reverse("activities:my_activities"))

    def test_pages_work_without_a_school_year(self):
        self.year.delete()
        self.client.force_login(self.student)
        self.assertContains(self.client.get(reverse("activities:vote")), "Noch kein Schuljahr")
        self.client.force_login(self.teacher)
        for name in ("my_activities", "rosters"):
            self.assertEqual(self.client.get(reverse(f"activities:{name}")).status_code, 200)


class VoteViewTests(ViewTestCase):
    def test_choose_and_withdraw(self):
        self.set_phase("vote")
        activity = self.make_activity()
        self.client.force_login(self.student)
        self.client.post(reverse("activities:vote_choose", args=[activity.pk]))
        self.assertEqual(Enrollment.objects.count(), 1)
        self.client.post(reverse("activities:vote_withdraw", args=[activity.pk]))
        self.assertEqual(Enrollment.objects.count(), 0)

    def test_choosing_requires_post(self):
        self.set_phase("vote")
        activity = self.make_activity()
        self.client.force_login(self.student)
        response = self.client.get(reverse("activities:vote_choose", args=[activity.pk]))
        self.assertEqual(response.status_code, 405)

    def test_overlap_is_shown_before_clicking(self):
        self.set_phase("vote")
        self.enroll(self.make_activity())
        self.make_activity(title="Judo")
        self.client.force_login(self.student)
        response = self.client.get(reverse("activities:vote"))
        self.assertContains(response, "Gleiche Zeit wie")
        self.assertContains(response, "Nicht wählbar")

    def test_offers_are_hidden_before_the_vote_starts(self):
        self.set_phase("offer")
        self.make_activity(title="Geheimprojekt")
        self.client.force_login(self.student)
        self.assertNotContains(self.client.get(reverse("activities:vote")), "Geheimprojekt")

    def test_removed_choice_is_visible_after_vote(self):
        self.set_phase("done")
        enrollment = self.enroll(self.make_activity())
        enrollment.status = Enrollment.Status.REMOVED
        enrollment.save()
        self.client.force_login(self.student)
        response = self.client.get(reverse("activities:vote"))
        self.assertContains(response, "Vom Lehrer entfernt")
        self.assertNotContains(response, "Wahl zurückziehen")


class OfferViewTests(ViewTestCase):
    def test_teacher_creates_own_activity(self):
        self.set_phase("offer")
        self.client.force_login(self.teacher)
        response = self.client.post(reverse("activities:activity_create"), self.form_data())
        self.assertRedirects(response, reverse("activities:my_activities"))
        self.assertEqual(Activity.objects.get().leader, self.teacher)

    def test_no_creating_outside_offer_period(self):
        self.set_phase("vote")
        self.client.force_login(self.teacher)
        self.client.post(reverse("activities:activity_create"), self.form_data())
        self.assertFalse(Activity.objects.exists())

    def test_no_changing_or_deleting_outside_offer_period(self):
        activity = self.make_activity()
        self.set_phase("vote")
        self.client.force_login(self.teacher)
        self.client.post(reverse("activities:activity_edit", args=[activity.pk]), self.form_data())
        self.client.post(reverse("activities:activity_delete", args=[activity.pk]))
        activity.refresh_from_db()
        self.assertEqual(activity.title, "Fußball")

    def test_foreign_activity_is_not_editable(self):
        self.set_phase("offer")
        activity = self.make_activity()
        self.client.force_login(self.other_teacher)
        for name in ("activity_edit", "activity_delete"):
            response = self.client.post(reverse(f"activities:{name}", args=[activity.pk]))
            self.assertEqual(response.status_code, 404)
        self.assertTrue(Activity.objects.filter(pk=activity.pk).exists())

    def test_invalid_input_shows_errors(self):
        self.set_phase("offer")
        self.client.force_login(self.teacher)
        response = self.client.post(
            reverse("activities:activity_create"),
            self.form_data(grade_from=9, grade_to=5, end_time="13:00"),
        )
        self.assertContains(response, "Die letzte Stufe darf nicht kleiner sein")
        self.assertContains(response, "Das Ende muss nach dem Beginn liegen")
        self.assertFalse(Activity.objects.exists())

    def test_grade_must_be_realistic(self):
        self.set_phase("offer")
        self.client.force_login(self.teacher)
        response = self.client.post(
            reverse("activities:activity_create"), self.form_data(grade_to=40)
        )
        self.assertContains(response, "zwischen 1 und 13")


class RosterViewTests(ViewTestCase):
    def test_lists_are_locked_until_vote_is_over(self):
        self.set_phase("vote")
        activity = self.make_activity()
        self.enroll(activity)
        self.client.force_login(self.teacher)
        self.assertContains(self.client.get(reverse("activities:rosters")), "Noch nicht verfügbar")
        for url in (
            reverse("activities:roster_detail", args=[activity.pk]),
            reverse("activities:rosters_csv"),
            reverse("activities:rosters_print"),
        ):
            self.assertRedirects(self.client.get(url), reverse("activities:rosters"))

    def test_teacher_sees_only_own_lists_admin_sees_all(self):
        self.set_phase("done")
        own = self.make_activity(title="Eigene")
        foreign = self.make_activity(title="Fremde", leader=self.other_teacher)
        self.client.force_login(self.teacher)
        response = self.client.get(reverse("activities:rosters"))
        self.assertContains(response, "Eigene")
        self.assertNotContains(response, "Fremde")
        detail = reverse("activities:roster_detail", args=[foreign.pk])
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse("activities:rosters")), own.title)
        self.assertEqual(self.client.get(detail).status_code, 200)

    def test_remove_and_restore(self):
        self.set_phase("done")
        enrollment = self.enroll(self.make_activity())
        self.client.force_login(self.teacher)
        self.client.post(reverse("activities:enrollment_remove", args=[enrollment.pk]))
        enrollment.refresh_from_db()
        self.assertEqual(enrollment.status, Enrollment.Status.REMOVED)
        self.client.post(reverse("activities:enrollment_restore", args=[enrollment.pk]))
        enrollment.refresh_from_db()
        self.assertEqual(enrollment.status, Enrollment.Status.CHOSEN)

    def test_foreign_teacher_cannot_remove(self):
        self.set_phase("done")
        enrollment = self.enroll(self.make_activity())
        self.client.force_login(self.other_teacher)
        response = self.client.post(
            reverse("activities:enrollment_remove", args=[enrollment.pk])
        )
        self.assertEqual(response.status_code, 404)

    def test_csv_contains_names_and_neutralises_formulas(self):
        self.set_phase("done")
        evil = make_user("schueler2", roles.ROLE_STUDENT, grade=6)
        evil.last_name = "=1+1"
        evil.save()
        self.enroll(self.make_activity(), evil)
        self.client.force_login(self.teacher)
        content = self.client.get(reverse("activities:rosters_csv")).content.decode("utf-8-sig")
        self.assertIn("'=1+1", content)
        self.assertIn("6a", content)

    def test_print_view_leaves_out_removed_students(self):
        self.set_phase("done")
        enrollment = self.enroll(self.make_activity())
        enrollment.status = Enrollment.Status.REMOVED
        enrollment.save()
        self.client.force_login(self.teacher)
        response = self.client.get(reverse("activities:rosters_print"))
        self.assertNotContains(response, "schueler1")

    def test_invalid_year_parameter(self):
        self.client.force_login(self.teacher)
        url = reverse("activities:rosters")
        self.assertEqual(self.client.get(url, {"jahr": "abc"}).status_code, 200)
        self.assertEqual(self.client.get(url, {"jahr": "999"}).status_code, 404)
