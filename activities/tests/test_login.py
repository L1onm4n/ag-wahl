"""Login über Keycloak: Claims von sso.oegym.de und Rücksprung-Adresse."""

import io
from urllib.parse import parse_qs, urlsplit

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.backends import KeycloakBackend

# Aufbau wie die echte Userinfo-Antwort, Daten verfremdet.
STUDENT = {
    "sub": "f:0000:oeg0000",
    "preferred_username": "oeg0000",
    "given_name": "Erika",
    "family_name": "Muster",
    "email": "oeg0000@oegym.de",
    "ucsschoolRole": ["student:school:OEG"],
    "groups": ["Domain Users OEG", "OEG-5a", "schueler-oeg"],
}
TEACHER = {
    "preferred_username": "mustermann",
    "given_name": "Max",
    "family_name": "Mustermann",
    "ucsschoolRole": ["teacher:school:OEG"],
    "groups": ["Domain Users OEG", "lehrer-oeg"],
}


class BackendTests(TestCase):
    def setUp(self):
        self.backend = KeycloakBackend()

    def test_student_is_created_with_class_and_grade(self):
        self.assertTrue(self.backend.verify_claims(STUDENT))
        user = self.backend.create_user(STUDENT)
        self.assertEqual(user.username, "oeg0000")
        self.assertEqual(user.get_full_name(), "Erika Muster")
        self.assertEqual(list(user.groups.values_list("name", flat=True)), ["schueler"])
        self.assertEqual((user.profile.school_class, user.profile.grade), ("5a", 5))

    def test_teacher_gets_teacher_group(self):
        user = self.backend.create_user(TEACHER)
        self.assertEqual(list(user.groups.values_list("name", flat=True)), ["lehrer"])
        self.assertIsNone(user.profile.grade)

    def test_unknown_role_is_rejected(self):
        self.assertFalse(self.backend.verify_claims({"preferred_username": "x", "groups": ["Domain Users OEG"]}))

    def test_admin_group_survives_login(self):
        user = self.backend.create_user(TEACHER)
        user.groups.create(name="ag-admin")
        self.backend.update_user(user, TEACHER)
        self.assertEqual(sorted(user.groups.values_list("name", flat=True)), ["ag-admin", "lehrer"])

    def test_existing_user_is_found_by_username(self):
        get_user_model().objects.create_user(username="OEG0000")
        self.assertEqual(self.backend.filter_users_by_claims(STUDENT).count(), 1)


@override_settings(
    APP_PUBLIC_URL="",
    OIDC_RP_CLIENT_ID="agwahl",
    OIDC_OP_AUTHORIZATION_ENDPOINT="https://sso.oegym.de/realms/ucs/protocol/openid-connect/auth",
)
class RedirectTests(TestCase):
    def redirect_uri(self):
        response = self.client.get(reverse("oidc_authentication_init"))
        self.assertEqual(response.status_code, 302)
        target = urlsplit(response["Location"])
        return target, parse_qs(target.query)

    def test_local_callback_and_keycloak_parameters(self):
        target, query = self.redirect_uri()
        self.assertEqual(f"{target.scheme}://{target.netloc}", "https://sso.oegym.de")
        self.assertEqual(query["client_id"], ["agwahl"])
        self.assertEqual(query["redirect_uri"], ["http://testserver/oidc/callback/"])
        self.assertEqual(query["code_challenge_method"], ["S256"])

    def test_public_url_is_used_behind_tunnel(self):
        # Die Middleware liest die Adresse beim ersten Aufruf des Test-Clients.
        with override_settings(APP_PUBLIC_URL="https://agwahl.oegym.de", ALLOWED_HOSTS=["agwahl.oegym.de"]):
            self.client.defaults["HTTP_HOST"] = "localhost:8000"
            _, query = self.redirect_uri()
        self.assertEqual(query["redirect_uri"], ["https://agwahl.oegym.de/oidc/callback/"])


class AdminCommandTests(TestCase):
    def test_teacher_becomes_admin_and_can_open_admin(self):
        from django.core.management import call_command

        user = KeycloakBackend().create_user(TEACHER)
        call_command("ag_admin", "MUSTERMANN", stdout=io.StringIO())
        user.refresh_from_db()
        self.assertTrue(user.is_staff)
        self.assertTrue(user.has_perm("activities.add_schoolyear"))
        self.client.force_login(user)
        self.assertEqual(self.client.get("/admin/activities/schoolyear/add/").status_code, 200)
        # Ein erneuter Login über Keycloak nimmt die Rechte nicht weg.
        KeycloakBackend().update_user(user, TEACHER)
        self.assertTrue(user.groups.filter(name="ag-admin").exists())

    def test_student_cannot_become_admin(self):
        from django.core.management import CommandError, call_command

        KeycloakBackend().create_user(STUDENT)
        with self.assertRaises(CommandError):
            call_command("ag_admin", "oeg0000")
