"""Paired weight, uncertainty and compound decision tests."""
from copy import deepcopy
from fractions import Fraction
import unittest

import numpy as np
import edit_statistics as s


def frame(endpoint="keyword"):
    return s.Panel(endpoint, tuple(i % 25 for i in range(59)), tuple(i % 3 == 0 for i in range(59)))


class Intervals(unittest.TestCase):
    def test_correspondence(self):
        base, other = frame(), frame("title")
        a, b = base.indices()
        x, y = other.indices()
        np.testing.assert_array_equal(a, x)
        self.assertFalse(np.array_equal(b, y))
        with self.assertRaises(ValueError):
            s.Panel("unknown", base.groups, base.omit)
        with self.assertRaises(ValueError):
            s.Panel("title", (1,) * 59, base.omit)
        with self.assertRaises(ValueError):
            s.Panel("title", base.groups, (True,) * 59)

    def test_weights(self):
        arr = np.random.default_rng(326).integers(-320, 321, (12, 59, 7), dtype=np.int64)
        plan = frame()
        for clean in (False, True):
            n, d = plan.means(arr, clean)
            for idx in range(7):
                means = []
                for label in sorted(set(plan.groups)):
                    group = [j for j, k in enumerate(plan.groups) if k == label and not (clean and plan.omit[j])]
                    if group:
                        means.append(Fraction(sum(int(sum(arr[i, group, idx])) for i in range(12)),
                                              12 * len(group) * 80))
                self.assertEqual(sum(means) / len(means), Fraction(int(n[idx]), d))

    def test_extreme(self):
        draws = np.arange(50000, dtype=np.int64)[::-1].copy()
        distribution = np.repeat(draws[:, None], s.DIM, axis=1)
        self.assertEqual(s.limits(distribution, 1)[6], dict(lower=20, low95=1250, high95=48749))
        fixed = [dict(positive=True)] * 2
        q = [dict(lower=0.0001)] * 3
        self.assertTrue(all(s.decide(1, 200, s.tests.TESTS[0], 1, 1, fixed, q).values()))
        self.assertFalse(s.decide(1, 201, s.tests.TESTS[0], 1, 1, fixed, q)["effect"])
        self.assertFalse(s.decide(1, 200, s.tests.TESTS[0], 0, 1, fixed, q)["authors"])
        self.assertFalse(s.decide(1, 200, s.tests.TESTS[0], 1, 0, fixed, q)["unaffected"])
        q[-1] = dict(lower=0)
        self.assertFalse(s.decide(1, 200, s.tests.TESTS[0], 1, 1, fixed, q)["quantiles"])

    def test_joint(self):
        values = np.ones((12, 59, s.DIM), dtype=np.int64)
        pair = [s.analyze(frame(endpoint), values) for endpoint in s.SEED]
        reached = s.joint(pair, True)
        self.assertTrue(reached["system"])
        self.assertFalse(s.joint(pair, False)["sustained"])
        wrong = deepcopy(pair)
        wrong[1]["tests"][0]["passed"] = False
        with self.assertRaises(ValueError):
            s.joint(wrong, True)
        values[:, :, 0] = 0
        values[:, :, 9] = -3
        values[6:, :, 41] = -1
        values[:6, :, 41] = 7
        mismatch = s.analyze(frame("title"), values)
        final = s.joint([pair[0], mismatch], True)
        self.assertFalse(final["improvement"])
        self.assertFalse(final["groups"]["errors"])
        self.assertTrue(final["groups"]["active"])
        self.assertFalse(mismatch["tests"][41]["checks"]["unaffected"])
        self.assertFalse(mismatch["tests"][0]["checks"]["quantiles"])


if __name__ == "__main__":
    unittest.main()
