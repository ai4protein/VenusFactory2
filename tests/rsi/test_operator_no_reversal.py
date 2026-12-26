"""Synthetic raw costs and hand-computed G5 feasible regrets."""
from copy import deepcopy
from unittest import TestCase

from scripts.evidence_lab import operator_no_reversal as review


def fixture():
    offers = {k: {} for k in ("paired", "mixed", "pooled", "parent", "empirical")}
    arms = ("aligned", "shuffled", "reject", "accept", "rollback", "empty", "empirical",
            "prior20", "all", "none")
    choices = {k: {str(p): [["R"*9]*50 for _ in range(6)] for p in range(1, 13)} for k in arms}
    levels = {k: {str(p): [[0.0]*50 for _ in range(6)] for p in range(1, 13)} for k in arms}
    # Fees in thousands of raw units. The first triple has chosen regrets
    # (2,0,2,0,0,0,0,3,3) and terminal savings at W positions of (1,-5,0).
    yz = [(-1, 3), (-1, 5), (-2, 1), (2, 0), (1, -5), (-1, 1), (0, 0), (-2, -1), (2, 1)]
    for i in range(1, 61):
        p = 1+(i-1) % 12
        parent = (20+p)*1000
        offers["parent"][str(i)] = [parent]*202
        offers["empirical"][str(i)] = [10000]*202
        for a, name in enumerate(("paired", "mixed", "pooled")):
            row = [parent]*202
            if i <= 24:
                row = [100000]*202
            else:
                j = ((i-25)//12)*3+a
                y, z = yz[j]
                row[50] -= 1000 if j not in (0, 5, 8) else -1000
                row[51] -= y*1000
                row[52] -= z*1000
                if j == 8:
                    row[53] -= 1000
                    row[55] -= p*1000
                if j == 2:
                    row[197] -= 1000
                    row[198] -= 3000
                    row[199] += 1000
                row[:50] = [8000]*50
                row[-2:] = [100, 700]
            offers[name][str(i)] = row
    for p in range(1, 13):
        codes = choices["aligned"][str(p)][5]
        codes[0] = "RAW" "AWR" "WAR"
        codes[1] = "R"*8+"W"
        codes[-1] = "RRA"+"R"*6
        costs = levels["aligned"][str(p)][5]
        costs[0] = 10000/288000
        costs[1] = p*1000/288000
        costs[-1] = 1000/288000
    return offers, choices, levels


class NoReversalTests(TestCase):
    def test_withdrawal_can_help_or_harm(self):
        inputs = fixture()
        original = deepcopy(inputs)
        result = review.contrast(*inputs)
        self.assertEqual(len(result), 12)
        for p, row in enumerate(result, 1):
            self.assertEqual(row, [4000, -p*1000]+[0]*48)
            self.assertTrue(all(type(v) is int for v in row))
        self.assertEqual(inputs, original)

    def test_ignores_earlier_columns_and_incomplete_tail(self):
        args = fixture()
        table = args[0]
        expected = review.contrast(*args)
        table["paired"]["1"][52] += 3000
        table["pooled"]["60"][49] += 1000
        table["mixed"]["25"][200] = 3000
        self.assertEqual(review.contrast(*args), expected)
        for arm in table.values():
            for row in arm.values():
                del row[-2:]
        self.assertEqual(review.contrast(*args), expected)

    def test_recomputes_the_original_regret_with_correct_denominator(self):
        offers, choices, levels = fixture()
        for malformed in (10000/16000, 10000/144000, 10000/288000+1e-6, float("nan"), False):
            levels["aligned"]["1"][5][0] = malformed
            with self.assertRaisesRegex(ValueError, "Regret mismatch"):
                review.contrast(offers, choices, levels)

    def test_missing_or_changed_action(self):
        offers, choices, levels = fixture()
        for malformed in ("RW", "R"*8+"B", list("R"*9), "R"*10):
            choices["aligned"]["1"][5][0] = malformed
            with self.assertRaisesRegex(ValueError, "nine ordered decisions"):
                review.contrast(offers, choices, levels)
        choices["aligned"]["1"][5][0] = "RAAAWRWAR"
        with self.assertRaisesRegex(ValueError, "Regret mismatch"):
            review.contrast(offers, choices, levels)

    def test_wrong_parents_and_incomplete_dimensions(self):
        offers, choices, levels = fixture()
        offers["parent"]["25"] = offers["parent"]["2"]
        with self.assertRaisesRegex(ValueError, "Parent mapping"):
            review.contrast(offers, choices, levels)
        offers["parent"]["25"] = offers["parent"]["1"]
        offers["paired"]["25"][50] = 100.0
        with self.assertRaisesRegex(ValueError, "integer costs"):
            review.contrast(offers, choices, levels)
        offers["paired"]["25"][50] = 100
        levels["aligned"]["1"][5].pop()
        with self.assertRaisesRegex(ValueError, "dimensions"):
            review.contrast(offers, choices, levels)
