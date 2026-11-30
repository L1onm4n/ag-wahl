"""Tests für die Rollenlogik. Laufen ohne Django:

    python3 -m unittest discover -s accounts/tests -t .
"""

import unittest

from accounts import roles

# Gekürzt aus einer echten Userinfo-Antwort von sso.oegym.de (Daten verfremdet).
STUDENT_CLAIMS = {
    "sub": "f:0000:oeg0000",
    "preferred_username": "oeg0000",
    "given_name": "Erika",
    "family_name": "Muster",
    "ucsschoolRole": ["student:school:OEG"],
    "groups": ["Domain Users OEG", "OEG-5a", "schueler-oeg"],
}

TEACHER_CLAIMS = {
    "preferred_username": "mustermann",
    "ucsschoolRole": ["teacher:school:OEG"],
    "groups": ["Domain Users OEG", "lehrer-oeg", "OEG-5a"],
}


class ExtractGroupsTests(unittest.TestCase):
    def test_plain_names(self):
        self.assertEqual(roles.extract_groups(STUDENT_CLAIMS), {"Domain Users OEG", "OEG-5a", "schueler-oeg"})

    def test_full_paths_are_reduced_to_last_segment(self):
        claims = {"groups": ["/schueler-oeg", "/klassen/OEG-5a"]}
        self.assertEqual(roles.extract_groups(claims), {"schueler-oeg", "OEG-5a"})

    def test_missing_or_empty_claim(self):
        self.assertEqual(roles.extract_groups({}), set())
        self.assertEqual(roles.extract_groups({"groups": None}), set())
        self.assertEqual(roles.extract_groups({"groups": []}), set())

    def test_single_string_value(self):
        self.assertEqual(roles.extract_groups({"groups": "lehrer-oeg"}), {"lehrer-oeg"})


class RoleTests(unittest.TestCase):
    def test_student_from_real_claims(self):
        self.assertEqual(roles.role_from_claims(STUDENT_CLAIMS), roles.ROLE_STUDENT)

    def test_teacher_from_real_claims(self):
        self.assertEqual(roles.role_from_claims(TEACHER_CLAIMS), roles.ROLE_TEACHER)

    def test_ucsschool_role_alone_is_enough(self):
        self.assertEqual(roles.role_from_claims({"ucsschoolRole": ["teacher:school:OEG"]}), roles.ROLE_TEACHER)
        self.assertEqual(roles.role_from_claims({"ucsschoolRole": "student:school:OEG"}), roles.ROLE_STUDENT)

    def test_group_alone_is_enough(self):
        self.assertEqual(roles.role_from_claims({"groups": ["schueler-oeg"]}), roles.ROLE_STUDENT)
        self.assertEqual(roles.role_from_claims({"groups": ["Lehrer-OEG"]}), roles.ROLE_TEACHER)

    def test_test_keycloak_groups(self):
        # Der Test-Keycloak hinter dem SSH-Tunnel nutzt andere Gruppennamen.
        self.assertEqual(roles.role_from_claims({"groups": ["oeg-schueler", "5a"]}), roles.ROLE_STUDENT)
        self.assertEqual(roles.role_from_claims({"groups": ["oeg-lehrer"]}), roles.ROLE_TEACHER)
        self.assertEqual(roles.school_classes_from_groups({"oeg-schueler", "5a"}), ["5a"])

    def test_other_school_is_ignored(self):
        claims = {"ucsschoolRole": ["student:school:ANDERE"], "groups": ["schueler-andere"]}
        self.assertIsNone(roles.role_from_claims(claims))

    def test_teacher_wins_when_both(self):
        claims = {"ucsschoolRole": ["student:school:OEG", "teacher:school:OEG"]}
        self.assertEqual(roles.role_from_claims(claims), roles.ROLE_TEACHER)

    def test_staff_and_unknown_have_no_role(self):
        self.assertIsNone(roles.role_from_claims({"ucsschoolRole": ["staff:school:OEG"]}))
        self.assertIsNone(roles.role_from_claims({"groups": ["Domain Users OEG"]}))
        self.assertIsNone(roles.role_from_claims({}))


class ClassTests(unittest.TestCase):
    def test_class_from_real_groups(self):
        groups = roles.extract_groups(STUDENT_CLAIMS)
        self.assertEqual(roles.school_classes_from_groups(groups), ["5a"])

    def test_two_digit_classes_sorted(self):
        self.assertEqual(roles.school_classes_from_groups({"OEG-10c", "OEG-6a"}), ["10c", "6a"])

    def test_case_insensitive_prefix(self):
        self.assertEqual(roles.school_classes_from_groups({"oeg-7b"}), ["7b"])

    def test_role_and_other_groups_are_not_classes(self):
        groups = {"schueler-oeg", "lehrer-oeg", "Domain Users OEG", "OEG-robotik", "ANDERE-5a"}
        self.assertEqual(roles.school_classes_from_groups(groups), [])


class GradeTests(unittest.TestCase):
    def test_one_and_two_digit_grades(self):
        self.assertEqual(roles.grade_from_class("5a"), 5)
        self.assertEqual(roles.grade_from_class("10b"), 10)

    def test_whitespace_is_ignored(self):
        self.assertEqual(roles.grade_from_class(" 7c "), 7)

    def test_not_derivable(self):
        self.assertIsNone(roles.grade_from_class(""))
        self.assertIsNone(roles.grade_from_class(None))
        self.assertIsNone(roles.grade_from_class("oeg"))

    def test_out_of_range(self):
        self.assertIsNone(roles.grade_from_class("0a"))
        self.assertIsNone(roles.grade_from_class("14a"))


if __name__ == "__main__":
    unittest.main()
