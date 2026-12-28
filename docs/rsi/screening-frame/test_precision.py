"""Synthetic checks of journal counts and the normal planning approximation."""

import json
from math import erfc, sqrt
import unittest

from precision import plan


_NEEDED = {"0.04": 45, "0.08": 179, "0.12": 402, "0.16": 714}


def _upper_tail(z):
    return erfc(z / sqrt(2)) / 2


class PrecisionTest(unittest.TestCase):
    def test_exact_cutoffs_and_unused_surplus(self):
        counts = [23, 24, 47, 48, 95, 96, 191, 192, 10000]
        out = plan(counts)
        self.assertEqual(set(out), {"24", "48", "96", "192"})
        self.assertEqual(out, plan(tuple(reversed(counts))))
        self.assertEqual(out, json.loads(json.dumps(out, allow_nan=False)))
        for key, units, positions in (
            ("24", 8, 192), ("48", 6, 288), ("96", 4, 384), ("192", 2, 384)
        ):
            row = out[key]
            self.assertEqual(set(row), {"units", "positions", "detectable", "needed"})
            self.assertEqual((row["units"], row["positions"]), (units, positions))
            self.assertEqual(row["needed"], _NEEDED)
            self.assertEqual(set(row["detectable"]), set(_NEEDED))

    def test_empty_or_too_small(self):
        for counts in ([], (), [1, 23]):
            for row in plan(counts).values():
                self.assertEqual(row, dict(
                    units=0, positions=0, detectable=dict.fromkeys(_NEEDED), needed=_NEEDED
                ))
        partial = plan([24])
        self.assertIsNone(partial["48"]["detectable"]["0.08"])
        self.assertAlmostEqual(partial["24"]["detectable"]["0.08"], 0.26714614, places=7)

    def test_independent_tail_probabilities(self):
        # Invert the standard normal survival function without NormalDist.
        lo, hi = 0.0, 8.0
        for _ in range(70):
            mid = (lo + hi) / 2
            if _upper_tail(mid) > 0.05 / 8:
                lo = mid
            else:
                hi = mid
        cutoff = (lo + hi) / 2
        out = plan([192] * 100)
        for row in out.values():
            for key, effect in row["detectable"].items():
                sd = float(key)
                z = effect * sqrt(row["units"]) / sd
                self.assertAlmostEqual(_upper_tail(cutoff - z), 0.80, places=13)
                n = row["needed"][key]
                self.assertGreaterEqual(_upper_tail(cutoff - 0.02 * sqrt(n) / sd), 0.80)
                self.assertLess(_upper_tail(cutoff - 0.02 * sqrt(n - 1) / sd), 0.80)

    def test_invalid_inputs(self):
        for bad in (None, True, 25, 3.0, "24", {24}, {24: 3}, iter([24]),
                    [0], [1, -1], (True,), [24, False], [24.0], ["24"], [[1]]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                plan(bad)


if __name__ == "__main__":
    unittest.main()
