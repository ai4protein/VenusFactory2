"""Small exhaustive and constructed cases for the audit of published decisions."""

from collections import Counter
from fractions import Fraction
from itertools import product
import unittest

import decision_audit as d


class MenuChecks(unittest.TestCase):
    def test_all_rounded_sums(self):
        for den in (4, 6):
            for n in range(-250, 251):
                self.assertEqual(d.nearest(n, den), round(Fraction(n, den)))

    def test_strata_and_columns(self):
        options = ["03"] * 24
        chosen = ("0"*6 + "1"*6 + "101010" + "110000")
        plan = d.select(options, chosen)
        observed = [[0]*4 for _ in range(8)]
        observed[3] = [1, 3, 5, 7]
        self.assertEqual(d.audit_sheet(plan, observed), [
            (0, 1, 0, 0), (0, 3, 2, 1), (0, 5, 2, 2), (0, 7, 4, 2),
        ])
        for menus, codes in ((["00"]*24, chosen), (options, chosen[:23]), (options, "2"*24)):
            with self.assertRaises(ValueError):
                d.select(menus, codes)

    def test_reordering_and_ties(self):
        old = (0, 0, 1)
        weights = [2, 3, 1]
        for new, label, cost, net in (
            (old, "identical", 0, 0), ((1, 0, 0), "reordered", 0, 0),
            ((1, 1, 2), "equal_score", 2, 0), ((0, 1, 1), "improved", 1, 1),
            ((2, 2, 2), "worsened", 3, -4),
        ):
            row = d.transition(old, new, weights)
            self.assertEqual((row[label], row["redistributed"], row["gain"]), (1, cost, net))
            self.assertEqual(row["gain"], row["positive"] + row["negative"])

    def test_step_and_tie_order(self):
        sheets = [[(0,)*4, (y, 0, 0, 0)] for y in (4, 2, 3)]
        # Restoring gains a half-unit relative to judge 1. Round the difference.
        held = [0, 1, 2]
        entry = [1, 0, "keep", 1, [0, 0, 0]]
        a, h, k = d.compare(sheets, 2, entry, held, True)
        self.assertEqual((a, h, k), (dict.fromkeys(d.ACTIONS, 0), {"keep": 1, "install": 2, "restore": 0}, "keep"))
        for bad in ([1, 0, "keep", 1, [0, 0, 1]], [1, 0, "install", 2, [0, 0, 0]]):
            with self.assertRaises(ValueError):
                d.compare(sheets, 2, bad, held, True)

    def test_blocked_and_failed(self):
        sheets = [[(0,)*4]*2]*3
        held = [5, 3, 5]
        for choice in ("failed", "repeat"):
            a, h, _ = d.compare(sheets, 2, [1, 0, choice, 1, None], held)
            self.assertEqual(h, {"keep": 3})
            self.assertEqual(a, {"keep": 0})
            v = d.account(a, h, "keep", 5)
            self.assertEqual((v["shortfall"], v["ceiling_minus_draft"]), (0, -2))
        a, h, _ = d.compare(sheets, 2, [1, 0, "restore", 0, [0, None, 1]], held)
        self.assertEqual(h, {"keep": 3, "restore": 5})
        self.assertEqual(a, {"keep": 0, "restore": 0})


class DecisionChecks(unittest.TestCase):
    def test_categories(self):
        terminal = dict(zip(d.ACTIONS, (3, 5, 4), strict=True))
        for label, gains in (("flat", [0, 0, 0]), ("tied", [0, 0, -2]),
                             ("disjoint", [0, -2, 1]), ("departure", [0, 1, 1])):
            a = d.account(dict(zip(d.ACTIONS, gains, strict=True)), terminal, "keep", 5)
            self.assertEqual((a["mistake_"+label], a["gap_"+label], a["keep_"+label]), (1, 2, 1))
            d.consistency(a)

    def test_cross_product_including_multiway_ties(self):
        total = Counter()
        for n in (1, 2, 3):
            keys = d.ACTIONS[:n]
            for x in product((-1, 0, 1), repeat=n-1):
                for y in product((0, 1, 2), repeat=n):
                    for i, k in enumerate(keys):
                        visible = (0,) + x
                        top = visible.index(max(visible))
                        a = d.account(dict(zip(keys, visible)), dict(zip(keys, y)), k, y[-1] if n == 1 else y[1])
                        self.assertEqual(a["shortfall"], max(y)-y[i])
                        self.assertEqual(a["gain"], y[i]-y[0])
                        self.assertEqual(a["native_minus_audit"], y[i]-y[top])
                        self.assertEqual(a["errs"], int(y[i] != max(y)))
                        d.consistency(a)
                        total.update(a)
        d.consistency(total)
        self.assertEqual(total["cells"], 3 + 54 + 729)
        total["gap_departure"] += 1
        with self.assertRaises(ValueError):
            d.consistency(total)


if __name__ == "__main__":
    unittest.main()
