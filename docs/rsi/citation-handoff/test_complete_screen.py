"""Calendar status cannot be changed by a journal's apparent eligibility."""

from copy import deepcopy
from unittest import TestCase

from complete_screen import classify


class CalendarMask(TestCase):
    def setUp(self):
        self.years = {
            "2022": dict(complete=True, covered=2, annual=2),
            "2023": dict(complete=False, covered=1, annual=8),
            "2024": dict(complete=True, covered=1, annual=1),
        }
        self.rows = [
            dict(calendar=False, withheld=True, date="2023-01-01"),
            dict(calendar=False, withheld=False, date="2022-04-06"),
            dict(calendar=True, withheld=True, date="2023-01-30"),
            dict(calendar=False, withheld=False, date="2024-01-25"),
        ]

    def test_distinguish_exclusions(self):
        open_years, counts = classify(self.rows, self.years)
        self.assertEqual(open_years, ["2022", "2024"])
        self.assertEqual(
            counts,
            dict(incomplete_calendar=1, date_in_complete_calendar=1, subject_to_identity_screen=2),
        )

    def test_second_year_incomplete(self):
        self.rows[-1].update(calendar=True, withheld=True)
        self.years["2024"]["complete"] = False
        good, counts = classify(self.rows, self.years)
        self.assertEqual((good, counts["incomplete_calendar"]), (["2022"], 2))

    def test_omission_forbidden(self):
        with self.assertRaises(ValueError):
            classify(self.rows[:2] + self.rows[3:], self.years)

    def test_unavailable_row_cannot_reenter(self):
        for change in (
            dict(withheld=False),
            dict(calendar=False, withheld=False),
            dict(calendar=False),
        ):
            new = deepcopy(self.rows)
            new[2].update(change)
            with self.assertRaises(ValueError):
                classify(new, self.years)

    def test_unconfirmed_calendar_cannot_pass(self):
        self.years["2024"]["annual"] += 1
        with self.assertRaises(ValueError):
            classify(self.rows, self.years)
