from copy import deepcopy
import unittest

import check_limits as c

np = c.np


class VerifyLimits(unittest.TestCase):
    def setUp(self):
        self.term = c.criteria.design()[0]
        self.raw = np.zeros((12, 5), dtype=np.int64)
        self.raw[0] = 3
        self.raw[2] = -2
        self.u = np.abs(self.raw)
        self.j = self.raw.sum(axis=0)
        self.ceiling = dict(effect=self.term.name, journal_total=5, omit_journal=4,
                            journal_intervals=[0, 8, 0], permits_pass=False)
        self.score = dict(effect=self.term.name, numerator=5, denominator=60*c.criteria.SCALE,
                          omitted_worst=[-10, 4], passes=False,
                          intervals={k: [-1, 8, -2] for k in ("writers", "journals", "joint")})
        self.limit = deepcopy(self.score)
        self.limit["omitted_worst"] = [10, 10]

    def check(self):
        return c.reconcile(self.term, self.raw, self.u, self.j, self.ceiling, self.score, self.limit)

    def test_accepts_cancellation_across_writers(self):
        self.assertEqual(self.check(), 1)
        self.assertEqual(c.bounds.remnant(self.j), 4)

    def test_decreased_cell_limit(self):
        self.u[2, 2] = 0
        with self.assertRaises(ValueError):
            self.check()

    def test_journal_cancellation_and_ordered_limits(self):
        self.j[0] = 0
        with self.assertRaises(ValueError):
            self.check()
        self.j[0] = 1
        self.ceiling["journal_intervals"][-1] = -3
        with self.assertRaises(ValueError):
            self.check()

    def test_impossible_claim(self):
        self.score["passes"] = True
        with self.assertRaises(ValueError):
            self.check()

    def test_mismatch_of_contrast_names(self):
        self.limit["effect"] += "_changed"
        with self.assertRaises(ValueError):
            self.check()
