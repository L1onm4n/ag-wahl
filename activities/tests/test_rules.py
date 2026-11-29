"""Tests der reinen Regeln. Laufen ohne Django:

    python3 -m unittest activities.tests.test_rules
"""

import unittest
from datetime import date, time

from activities import rules

MON, TUE = 0, 1


class OverlapTests(unittest.TestCase):
    def test_partial_overlap(self):
        self.assertTrue(rules.times_overlap(MON, time(14, 15), time(15, 50), MON, time(15, 0), time(16, 30)))

    def test_identical_times(self):
        self.assertTrue(rules.times_overlap(MON, time(14, 15), time(15, 50), MON, time(14, 15), time(15, 50)))

    def test_one_inside_the_other(self):
        self.assertTrue(rules.times_overlap(MON, time(14, 0), time(17, 0), MON, time(15, 0), time(16, 0)))

    def test_touching_is_not_overlap(self):
        self.assertFalse(rules.times_overlap(MON, time(14, 15), time(15, 50), MON, time(15, 50), time(17, 0)))
        self.assertFalse(rules.times_overlap(MON, time(15, 50), time(17, 0), MON, time(14, 15), time(15, 50)))

    def test_different_weekday(self):
        self.assertFalse(rules.times_overlap(MON, time(14, 15), time(15, 50), TUE, time(14, 15), time(15, 50)))


class GradeTests(unittest.TestCase):
    def test_inside_range_including_borders(self):
        self.assertTrue(rules.grade_in_range(5, 5, 7))
        self.assertTrue(rules.grade_in_range(6, 5, 7))
        self.assertTrue(rules.grade_in_range(7, 5, 7))

    def test_outside_range(self):
        self.assertFalse(rules.grade_in_range(4, 5, 7))
        self.assertFalse(rules.grade_in_range(8, 5, 7))

    def test_unknown_grade_fits_nowhere(self):
        self.assertFalse(rules.grade_in_range(None, 5, 7))


class FullTests(unittest.TestCase):
    def test_without_limit_never_full(self):
        self.assertFalse(rules.is_full(0, None))
        self.assertFalse(rules.is_full(500, None))

    def test_full_when_limit_reached_or_exceeded(self):
        self.assertFalse(rules.is_full(11, 12))
        self.assertTrue(rules.is_full(12, 12))
        self.assertTrue(rules.is_full(15, 12))


class PeriodTests(unittest.TestCase):
    def test_valid_periods(self):
        errors = rules.period_errors(date(2027, 8, 1), date(2027, 8, 31), date(2027, 9, 1), date(2027, 9, 14))
        self.assertEqual(errors, [])

    def test_offer_end_before_start(self):
        errors = rules.period_errors(date(2027, 8, 31), date(2027, 8, 1), date(2027, 9, 1), date(2027, 9, 14))
        self.assertEqual(len(errors), 1)

    def test_vote_end_before_start(self):
        errors = rules.period_errors(date(2027, 8, 1), date(2027, 8, 31), date(2027, 9, 14), date(2027, 9, 1))
        self.assertEqual(len(errors), 1)

    def test_overlapping_periods(self):
        errors = rules.period_errors(date(2027, 8, 1), date(2027, 9, 5), date(2027, 9, 1), date(2027, 9, 14))
        self.assertEqual(len(errors), 1)

    def test_offer_end_on_vote_start_is_overlap(self):
        # Die Grenzen gelten einschließlich: derselbe Tag wäre in beiden Zeiträumen.
        errors = rules.period_errors(date(2027, 8, 1), date(2027, 9, 1), date(2027, 9, 1), date(2027, 9, 14))
        self.assertEqual(len(errors), 1)


if __name__ == "__main__":
    unittest.main()
