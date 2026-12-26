"""Hand-sized checks for a historical diagnostic. Run with unittest."""
from fractions import Fraction
from itertools import product
import unittest
import numpy as np

import support as s


class SupportChecks(unittest.TestCase):
    def test_columns_use_only_the_required_pools(self):
        rows = np.array(list(product((-918, 0, 37, 918), (-5, 0, 5), (-2, 0, 2), (-1, 1))),
                        dtype=np.int64)
        expected = []
        for j, k in s.GRID:
            p, r = Fraction(j, 20), Fraction(k, 4)
            line = []
            for g, a, b, _ in rows.tolist():
                h, x, y = Fraction(g, 918), Fraction(a, 5), Fraction(a+b, 7)
                enter = p*h+(1-p)*x+r*abs(h-x) > 0
                stay = p*h+(1-p)*y > 0
                line.append(0 if not enter else 1+stay)
            expected.append(line)
        np.testing.assert_array_equal(s.decisions(rows), expected)

    def test_rotation_respects_actions_and_groups(self):
        actions = np.array(([0, 1, 0, 1, 2]+[0]*43)*2, dtype=np.int64)
        c = np.arange(96)
        rotated = s.relabel(c, actions)
        np.testing.assert_array_equal(rotated[:5], [2, 3, 5, 1, 4])
        np.testing.assert_array_equal(rotated[[47, 48, 95]], [0, 50, 48])
        self.assertEqual(c.tolist(), list(range(96)))

    def test_untouched_and_absent_options(self):
        flat = np.zeros(len(s.GRID), dtype=np.int64)
        for target in s.TARGETS:
            self.assertEqual(s.GRID[s.best(flat, target)], target)
        flat[s.GRID.index((10, 1))] = flat[s.GRID.index((6, 0))] = 2
        self.assertEqual(s.GRID[s.best(flat, (10, 0))], (6, 0))
        self.assertEqual(s.GRID[s.best(flat, (10, -1), True)], (10, -1))

    def test_outcome_changes_no_prospective_edit(self):
        rng = np.random.default_rng(665)
        train, test = rng.integers(-9, 10, size=(2, 12, 48, 4), dtype=np.int64)
        before = s.snapshot(train, test)[0]
        test[:, :, -1] *= -1
        after = s.snapshot(train, test)[0]
        for left, right in zip(before, after, strict=True):
            for name in ("start", "full", "axis", "rotate"):
                for key in ("j", "k", "actions", "changed"):
                    self.assertEqual(left[name][key], right[name][key])

    def test_terminal_error_can_be_profitable(self):
        c = np.array([-1, 1, 0])
        b = np.array([5, -2, 1])
        acts = np.array([[0, 0, 0], [2, 1, 1]])
        entry = s.metrics(1, 0, acts, s.returns(acts, b, c), c)
        self.assertEqual(entry["score"], 3)
        self.assertEqual((entry["benefit"], entry["cost"]), (5, 2))
        self.assertEqual(entry["errors"], [0, 1, 1])
        self.assertEqual(entry["ties"], [0, 1, 0])


if __name__ == "__main__":
    unittest.main()
