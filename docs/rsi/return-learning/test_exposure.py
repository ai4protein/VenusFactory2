"""Synthetic opportunity and counterfactual tests for exposure.py."""

from itertools import product
import unittest

from exposure import exposure


WRONG = (0, 3, 0, 3)
MISSED = (0, 3, 2, 0)
GOOD_RETURN = (0, 3, 0, 0)
GOOD_REFUSAL = (0, 3, 2, 3)
EQUAL = (0, 0, 1, 1)
BOTH = [WRONG, MISSED] * 3
NEITHER = [GOOD_RETURN, GOOD_REFUSAL] * 3


class TestExposure(unittest.TestCase):
    def test_visible_history_without_any_changeable_forecast(self):
        # Repeating this panel in four waves passes the original opportunity
        # screen. For every target, recent wins and equals the old estimate.
        panel = (BOTH + [(0, 0, 1, j % 4) for j in range(6)]) * 3
        report = exposure(panel)
        for bucket in report.values():
            self.assertEqual(bucket["history_errors"], 9)
            self.assertEqual(bucket["history_groups"], 3)
            for field in ("changeable", "nonzero", "flip_net", "flip_cost",
                          "changeable_groups", "nonzero_groups", "flip_saved"):
                self.assertEqual(bucket[field], 0)
        self.assertEqual(report["missed"]["exposed"], 18)
        self.assertEqual(report["missed"]["exposed_groups"], 3)
        self.assertEqual(report["wrong"]["exposed"], 0)

    def test_signs_units_and_group_denominators(self):
        targets = [WRONG, GOOD_RETURN, MISSED, GOOD_REFUSAL, EQUAL, EQUAL]
        report = exposure((BOTH + targets) * 3)
        for key, total in (("wrong", 6), ("missed", 12)):
            counts = report[key]
            self.assertEqual(counts["targets"], total)
            self.assertEqual(counts["exposed"], total)
            for stage in ("changeable", "nonzero"):
                self.assertEqual(counts[stage], 6)
                self.assertEqual(counts[stage + "_groups"], 3)
            self.assertEqual(counts["flip_helpful"], 3)
            self.assertEqual(counts["flip_harmful"], 3)
        self.assertEqual(report["wrong"]["flip_saved"], 3 * 16848)
        self.assertEqual(report["wrong"]["flip_cost"], 3 * 9072)
        self.assertEqual(report["wrong"]["flip_net"], 3 * (16848 - 9072))
        self.assertEqual(report["missed"]["flip_saved"], 3 * 25920)
        self.assertEqual(report["missed"]["flip_net"], 0)

    def test_no_feedback_from_targets_other_groups_or_opposite_bucket(self):
        panel = [WRONG] * 6 + BOTH + (NEITHER + BOTH) * 2
        report = exposure(panel)
        self.assertEqual(report["wrong"]["history_errors"], 6)
        self.assertEqual(report["wrong"]["exposed"], 3)
        self.assertEqual(report["wrong"]["nonzero_groups"], 1)
        self.assertEqual(report["missed"]["targets"], 9)
        self.assertEqual(report["missed"]["exposed"], 0)

    def test_against_direct_squared_errors(self):
        for x, y, t, z in product(range(4), repeat=4):
            def loss(p, k):
                return k * (120 - p) ** 2 + (3 - k) * p ** 2
            r, c, q = 24 * (x + 1), 15 * (x + y + 1), 24 * (y + 1)
            b = q if loss(q, t) < loss(c, t) else c
            restore = loss(r, t) < loss(b, t)
            key = "wrong" if restore else "missed"
            delta = loss(b, z) - loss(r, z)
            panel = (BOTH + [(x, y, t, z)] * 6) * 3
            report = exposure(panel)[key]
            self.assertEqual(report["exposed"], 18)
            self.assertEqual(report["changeable"], 18 * (b != r))
            self.assertEqual(report["nonzero"], 18 * (delta != 0))
            self.assertEqual(report["flip_net"], 18 * (-delta if restore else delta))

    def test_malformed_panel(self):
        for panel in (BOTH, BOTH * 7, BOTH * 5 + BOTH[:5] + [(4, 0, 0, 0)]):
            with self.assertRaises(ValueError):
                exposure(panel)


if __name__ == "__main__":
    unittest.main()
