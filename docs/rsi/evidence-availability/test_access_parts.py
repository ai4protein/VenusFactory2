"""Exact exchange arithmetic and replay using generated numerical programs."""
from copy import deepcopy
from itertools import permutations
import unittest

import access_contributions as effects
import access_parts as design
from availability import pack, sha
from test_access_archive import fixture
from test_access_score import exercise


class Losses(unittest.TestCase):
    def test_all_orders(self):
        for values in permutations((15, 7, 23, -2)):
            with self.subTest(values=values):
                a, b, c, d = values
                first, second, joint, interaction = effects.factors(values, higher=False)
                self.assertEqual(joint, a-d)
                self.assertEqual(first, 2*(a-b)+interaction)
                self.assertEqual(second, 2*(a-c)+interaction)
                reverse = (d, c, b, a)
                self.assertEqual(effects.factors(reverse, higher=False), (-first, -second, -joint, interaction))
                self.assertEqual(effects.factors(values, higher=True), (-first, -second, -joint, -interaction))
        self.assertEqual(effects.factors([11, 7, 11, 7], higher=False), (8, 0, 4, 0))

    def test_formula_pairing(self):
        fit, sample, records = fixture()
        first = design.choices.library(records)[:4]
        other = design.alternate.programs(records)[:4]
        group = sample["tasks"]["supplements"][0]
        for rotation in range(4):
            a = design.original(fit, group, rotation, first)
            b = design.replica(fit.describe(), group, rotation, other)
            self.assertEqual(len(design.GRID), 17)
            self.assertEqual(pack(a), pack(b))
            self.assertEqual(len(a[0][3]), 17)
            for _, _, _, cases, _ in a:
                self.assertEqual(len(cases[7][1]), 4)

    def test_costs_and_offers(self):
        fit, _, receipts = fixture()
        _, tables, _, args = exercise()
        groups, labels, params, library, _ = args
        original = design.original(fit, groups[0], 0, design.choices.library(receipts))
        records = [sha(pack(original))]
        data = effects.table(tables["cells"], 1)
        changes, cases = effects.summarize("trial", groups, labels, library, params, records, data)
        self.assertEqual((len(changes), len(cases)), (54, 60))
        self.assertEqual(sum(x[5] for x in cases), 36*4)
        self.assertTrue(any(x[4] == "absent" and x[5] for x in cases))
        self.assertEqual(sum(c[8] for c in cases), sum(data[0,b,s,1]["E"]-data[0,b,s,5]["E"]
                         for b in range(12) for s in design.w.ARMS))
        for c in changes:
            self.assertAlmostEqual(float(c[10])+float(c[11]), float(c[12]), places=10)
            sign = 1 if c[4] == "A" else -1
            self.assertAlmostEqual(sign*(float(c[9])-float(c[6])), float(c[12]), places=10)
        rb = deepcopy(data)
        rb[0, 0, "paired", 2]["J"] += 1
        with self.assertRaises(ValueError):
            effects.summarize("trial", groups, labels, library, params, records, rb)
        with self.assertRaises(ValueError):
            effects.summarize("trial", groups, labels, library, params, ["a"*64], data)

    def test_every_missing_offer(self):
        fit, sample, receipts = fixture()
        for row in receipts:
            row.update(status="invalid_expression", rule=None)
        x = sample["tasks"]["text"][0]
        left = design.original(fit, x, 1, design.choices.library(receipts))
        right = design.replica(fit.describe(), x, 1, design.alternate.programs(receipts))
        self.assertEqual(sha(pack(left)), sha(pack(right)))
        for _, _, cold, grid, active in left:
            self.assertTrue(all(z == cold[0] for z in cold))
            self.assertTrue(all(z == grid[0] for z in grid))
            self.assertTrue(all(design.label(active[g-1], active[g], g) == "absent" for g in range(1, 5)))
        changed = deepcopy(active[4])
        changed[0][4] = 99
        self.assertRaises(ValueError, design.label, active[3], changed, 4)

    def test_classification(self):
        keep = [[0], [0, None, None], 0, [0, 0], 0, []]
        trial = [[0], [0, 1, None], 0, [0, 0], 1, []]
        installed = [[0, 1], [1, None, 0], 1, [0, 0], 0, []]
        back = [*installed[:4], 2, []]
        self.assertEqual(design.label([keep]*4, [trial]+[installed]*3, 1), "retained")
        self.assertEqual(design.label([keep]*4, [trial, back, keep, keep], 1), "returned")
        second = [[0, 1], [1, 2, 0], 1, [0, 0], 2, []]
        self.assertEqual(design.label([trial]+[installed]*3, [trial, second, keep, keep], 2), "declined_other")
        self.assertEqual(design.label([trial, back, keep, keep], [trial, second, keep, keep], 2), "declined_same")


if __name__ == "__main__":
    unittest.main()
