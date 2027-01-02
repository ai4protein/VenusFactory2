"""Use invented papers to check attainable margins by exhaustive labelling."""
from collections import Counter
from itertools import product
from unittest import TestCase

from source import SUBJECTS
import alert_aggregate as stats
import alert_paths as paths
from test_alert_paths import invented, example
import alert_inputs
import possible


class Ranges(TestCase):
    def test_exhaustive_in_both_fields(self):
        cases = alert_inputs.subjects(*example())
        laws = paths.histories(invented())[0]
        rows = [paths.project(cases[i], laws) for i in (0, 1, 300, 301)]
        results = possible.compute(rows, dict.fromkeys(SUBJECTS, 2))
        for key in SUBJECTS:
            selected = [r for r in rows if r["subject"] == key]
            scores = [[stats.grade(r, y) for y in (0, 1)] for r in selected]
            for c in possible.margins():
                totals = [sum(c.sums(scores[i][y], b) for i, y in enumerate(labels) for b in range(9))
                          for labels in product((0, 1), repeat=len(scores))]
                row = results[key][c.name]
                self.assertEqual((min(totals), max(totals)), (row["lower"], row["upper"]))
                self.assertEqual(row["denominator"], 18_000_000)
                self.assertEqual(row["attainable"], max(totals) >= 36000)

    def test_same_label_across_writers(self):
        # Swapping the forecasts between two writers cancels their entire difference.
        test = next(t for t in possible.margins() if t.name == "D_G5_G1")
        programs = {}
        for b, (p, q) in enumerate([(300, 700), (700, 300)]+[(200, 200)]*7):
            for g, probability in ((1, p), (5, q)):
                programs[stats.case(b, "matched", g)] = {"forecasts": {"D": probability}}
        self.assertEqual(possible.coefficients({"programs": programs}, test), (0, 0, 7))

    def test_exact_margin_and_inconsistent_second_method(self):
        self.assertTrue(possible.enough(18000, 1))
        self.assertFalse(possible.enough(17999, 1))
        self.assertRaises(ValueError, possible.increment, Counter(), 0, 0, 0, 1, 8)
        self.assertRaises(ValueError, possible.compute, [], dict.fromkeys(SUBJECTS, 1))
