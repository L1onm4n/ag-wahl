"""Vorführrolle: Für Mitglieder von "ag-vorfuehrung" gelten die Zeiträume nicht."""

import io

from django.contrib.auth.models import Group
from django.core.management import call_command
from django.urls import reverse

from accounts import roles
from activities import services
from activities.models import Activity, Enrollment

from .test_views import ViewTestCase


class PresenterTests(ViewTestCase):
    def setUp(self):
        super().setUp()
        self.presenter = self.teacher
        self.presenter.groups.add(Group.objects.create(name=roles.PRESENTER_GROUP_NAME))

    def test_can_offer_outside_offer_period(self):
        self.set_phase("done")
        self.client.force_login(self.presenter)
        page = self.client.get(reverse("activities:my_activities"))
        self.assertContains(page, "Neue AG anbieten")
        self.assertContains(page, "Vorführmodus")
        response = self.client.post(reverse("activities:activity_create"), self.form_data())
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Activity.objects.filter(title="Schach").exists())

    def test_normal_teacher_still_blocked(self):
        self.set_phase("done")
        self.client.force_login(self.other_teacher)
        self.client.post(reverse("activities:activity_create"), self.form_data())
        self.assertFalse(Activity.objects.filter(title="Schach").exists())
        self.assertNotContains(self.client.get(reverse("activities:my_activities")), "Vorführmodus")

    def test_rosters_open_during_vote(self):
        self.set_phase("vote")
        activity = self.make_activity()
        entry = self.enroll(activity)
        self.client.force_login(self.presenter)
        self.assertContains(self.client.get(reverse("activities:rosters")), activity.title)
        self.assertContains(self.client.get(reverse("activities:roster_detail", args=[activity.pk])), "Entfernen")
        self.assertEqual(self.client.get(reverse("activities:rosters_print")).status_code, 200)
        self.assertEqual(self.client.get(reverse("activities:rosters_csv"))["Content-Type"], "text/csv; charset=utf-8")
        self.client.post(reverse("activities:enrollment_remove", args=[entry.pk]))
        entry.refresh_from_db()
        self.assertEqual(entry.status, Enrollment.Status.REMOVED)

    def test_rosters_still_closed_for_normal_teacher(self):
        self.set_phase("vote")
        activity = self.make_activity(leader=self.other_teacher)
        entry = self.enroll(activity)
        with self.assertRaises(services.RuleViolation):
            services.remove(entry, self.other_teacher)

    def test_command_gives_and_takes_both_roles(self):
        call_command("ag_admin", self.other_teacher.username, "--vorfuehrung", stdout=io.StringIO())
        names = set(self.other_teacher.groups.values_list("name", flat=True))
        self.assertTrue({roles.ADMIN_GROUP_NAME, roles.PRESENTER_GROUP_NAME} <= names)
        call_command("ag_admin", self.other_teacher.username, "--remove", stdout=io.StringIO())
        names = set(self.other_teacher.groups.values_list("name", flat=True))
        self.assertFalse(names & {roles.ADMIN_GROUP_NAME, roles.PRESENTER_GROUP_NAME})
