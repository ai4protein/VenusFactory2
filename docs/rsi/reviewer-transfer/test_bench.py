from copy import deepcopy
import json
from itertools import permutations
from unittest import TestCase

from bench import ARMS, QUOTA, act, archive, mask, pack
from measure import DEN, UNIT, assigned, bounds, check_counts, loss, matched_comparisons, operational, outcomes
from menu import Case


def journal(i):
    return tuple(Case((i * k, i * (8-k)) + (0,)*8,
                      (DEN//3, k*DEN//10, (8-k)*DEN//10)) for k in range(9))


class Comparison(TestCase):
    def test_exact_permutation(self):
        j = journal(1)
        choices = {tuple(1 if a == i else 2 if a == k else 0 for a in range(9))
                   for i, k in permutations(range(9), 2)}
        totals = [loss(j, x) for x in choices]
        self.assertEqual(len(totals), 72)
        b = bounds([j], [QUOTA])
        self.assertEqual((min(totals), max(totals)), (b["low"][0], b["high"][0]))
        self.assertEqual(sum(totals), b["random"][0]*72)
        t, _ = assigned([[(0,)*7+(1, 2)]], [j])
        self.assertAlmostEqual(t["mix"]+t["allocation"], t["gain"])
        self.assertAlmostEqual(t["allocation"], (b["random"][0] - loss(j, (0,)*7+(1, 2)))*10000/UNIT)
        self.assertGreater(t["constrained_regret"], 0)

    def test_inclusive_and_strict(self):
        val = UNIT//2
        raw = {a: [[[val]*2 for _ in range(5)] for _ in range(3)] for a in ARMS}
        fixed = {"audit": [val + UNIT//10000]*2, "keep": [val + UNIT//10000]*2, "ridge": [val]*2}
        gains, tests = matched_comparisons(raw, fixed)
        self.assertEqual(gains["audit"], 1)
        self.assertTrue(tests["audit"] and tests["keep"])
        self.assertFalse(tests["ridge"] or tests["absent"])
        fixed["keep"][0] -= 1
        fixed["ridge"][0] += 1
        _, newer = matched_comparisons(raw, fixed)
        self.assertTrue(newer["ridge"] and not newer["keep"])

    def test_comparators(self):
        thresholds = dict(keep=True, install=True, restore=True, audit=True, ridge=True,
                          shrunk=True, reassigned=False, absent=False)
        self.assertTrue(operational(thresholds))
        for name in ("keep", "install", "restore", "audit", "ridge", "shrunk"):
            self.assertFalse(operational(thresholds | {name: False}))

    def test_inputs(self):
        y = [[[[[500000]*20, [0]*20] for _ in range(2)]]]
        z = deepcopy(y)
        z[0][0][0][1][16] = 1
        self.assertEqual(mask(y), mask(z))
        z[0][0][0][1][15] = 1
        self.assertNotEqual(mask(y), mask(z))
        with self.assertRaises(ValueError):
            check_counts([(0,)*9], [QUOTA])

    def test_complete_synthetic_run(self):
        rows = [journal(1), journal(-1), journal(0)]
        x = tuple(tuple(c.features for c in j) for j in rows)
        program = act(x, *archive())
        frozen = json.loads(pack(program))
        orders = [list(range(9))]*len(rows)
        for mode in ("free", "fixed", "adaptive"):
            r = outcomes(mode, frozen, rows, orders, 4)
            if mode == "fixed":
                self.assertFalse(r["passes"])
                self.assertEqual(len(r["inference"]["contrasts"]), 10)
                self.assertEqual(r["arms"]["matched"][4]["summary"]["selected"], [63, 9, 9])
            if mode == "adaptive":
                self.assertEqual(r["static"]["audit"], free["static"]["audit"])
            if mode == "free":
                free = r
                self.assertEqual(r["static"]["keep"], [UNIT//3]*3)
        self.assertEqual(frozen["quotas"][2], [9, 0, 0])
        self.assertEqual(frozen["reference"]["audit"]["fixed"][2], [0]*7+[1, 2])
