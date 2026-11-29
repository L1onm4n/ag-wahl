"""Tests für die Rollenlogik. Laufen ohne Django:

    python3 -m unittest discover -s accounts/tests -t .
"""

import unittest

from accounts import roles


class ExtractGroupsTests(unittest.TestCase):
    def test_plain_names(self):
        claims = {"groups": ["oeg-schueler", "5a"]}
        self.assertEqual(roles.extract_groups(claims), {"oeg-schueler", "5a"})

    def test_full_paths_are_reduced_to_last_segment(self):
        claims = {"groups": ["/oeg-schueler", "/klassen/5a"]}
        self.assertEqual(roles.extract_groups(claims), {"oeg-schueler", "5a"})

    def test_missing_or_empty_claim(self):
        self.assertEqual(roles.extract_groups({}), set())
        self.assertEqual(roles.extract_groups({"groups": None}), set())
        self.assertEqual(roles.extract_groups({"groups": []}), set())

    def test_single_string_value(self):
        self.assertEqual(roles.extract_groups({"groups": "oeg-lehrer"}), {"oeg-lehrer"})


class RoleTests(unittest.TestCase):
    def test_student(self):
        self.assertEqual(roles.role_from_groups({"oeg-schueler", "5a"}), roles.ROLE_STUDENT)

    def test_teacher(self):
        self.assertEqual(roles.role_from_groups({"oeg-lehrer"}), roles.ROLE_TEACHER)

    def test_teacher_wins_when_both(self):
        groups = {"oeg-schueler", "oeg-lehrer"}
        self.assertEqual(roles.role_from_groups(groups), roles.ROLE_TEACHER)

    def test_no_role_group_means_no_role(self):
        self.assertIsNone(roles.role_from_groups({"5a", "irgendeine-gruppe"}))
        self.assertIsNone(roles.role_from_groups(set()))


class ClassTests(unittest.TestCase):
    def test_classes_found_and_sorted(self):
        groups = {"oeg-schueler", "6a", "5b", "10c"}
        self.assertEqual(roles.school_classes_from_groups(groups), ["10c", "5b", "6a"])

    def test_role_groups_are_not_classes(self):
        self.assertEqual(roles.school_classes_from_groups({"oeg-schueler", "oeg-lehrer"}), [])

    def test_case_insensitive(self):
        self.assertEqual(roles.school_classes_from_groups({"5A"}), ["5A"])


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
