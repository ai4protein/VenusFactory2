"""Synthetic and historical checks of phase sensitivity, without model receipts."""
from itertools import product
import json
import unittest

import numpy as np

import sensitivity as s


class Sensitivity(unittest.TestCase):
    def test_all_assignments_and_symmetry(self):
        orders = list(s.assignments())
        self.assertEqual(orders[0], tuple(range(6)))
        self.assertEqual(len(set(orders)), 90)
        for order in orders:
            self.assertEqual(sorted(order), list(range(6)))
            self.assertTrue(all(a < b for a, b in zip(order[::2], order[1::2])))
        for column in (0, 2, 4):
            for i in range(6):
                self.assertEqual(sum(i in row[column:column+2] for row in orders), 30)

    def test_small_grid_of_scalar_payoffs(self):
        cases = list(product((-1, 0, 1), repeat=6))
        for parent in s.PARENTS:
            arrays = s.components(parent, *np.array(cases, dtype=np.int64).T)
            for i, (x, y, u, v, h, j) in enumerate(cases):
                a, b, c = x+y, u+v, h+j
                first, second = {
                    "original": (a, a+b),
                    "cautious": (a-abs(x-y)/2, b-abs(u-v)/2),
                    "permissive": (a+abs(x-y)/2, b),
                }[parent]
                action = "R" if first <= 0 else ("W" if second <= 0 else "A")
                trial_value = (b+c) if second > 0 else b
                observed = 0 if action == "R" else trial_value
                best_trial = max(b, b+c)
                row = {k: int(v[i]) for k, v in arrays.items()}
                self.assertEqual(row[action], 1)
                self.assertEqual(row["regret"], max(0, b, b+c)-observed)
                self.assertEqual(row["continuation"], 0 if action == "R" else best_trial-observed)
                self.assertEqual(row["disagree"],
                                 action == "R" and ((trial_value > 0) != (c > 0)))
                self.assertEqual(row["terminal_only"]+row["trial_only"], row["disagree"])
                self.assertEqual(row["feasible_missed"], max(0, trial_value) if action == "R" else 0)
                self.assertLessEqual(row["feasible_missed"], row["missed"])
                self.assertEqual(row["protected_losing"], action == "W" and b < 0 and b+c < b)
                self.assertEqual(row["tie_losing"], action == "W" and b < 0 and b+c == b)

    def test_deletion_removes_all_offers_within_source(self):
        x = np.arange(20, dtype=np.int64).reshape(4, 5)
        sources = [[1, 4], [0], [2, 3]]
        rows = s.deletion_rows(dict(x=x, y=x % 7 == 4), sources)
        missing = [x] + [np.delete(x, idx, axis=1) for idx in sources]
        missing += [np.delete(x, group, axis=0) for group in range(4)]
        self.assertEqual(rows, [dict(x=int(v.sum()), y=int((v % 7 == 4).sum())) for v in missing])
        self.assertIsNone(s.ratio({"R": 0, "disagree": 0}, "disagree_R"))
        self.assertEqual(s.describe([0, None, 1]), dict(defined=2, minimum=0, median=0.5, maximum=1))

    def test_archive_reconstruction(self):
        expected = json.loads((s.HERE / "sensitivity.json").read_bytes())
        actual = json.loads(json.dumps(s.compute(), allow_nan=False))
        self.assertEqual(actual, expected)
        baseline = actual["parents"]["original"]["totals"][0]
        self.assertEqual((baseline["R"], baseline["disagree"]), (6920, 3232))
        self.assertEqual((baseline["W"], baseline["missed_benefit"]), (1288, 651))
        self.assertEqual((baseline["entry"], baseline["regret"]), (6265757748, 8532280440))
        for name, panel in actual["parents"].items():
            for row in panel["totals"]:
                self.assertEqual(row["R"] + row["W"] + row["A"], 14100)
                self.assertEqual(row["protected"] + row["tie"] + row["missed_benefit"], row["W"])
                if name == "original":
                    self.assertEqual(row["W"], row["losing"])
            for key, summary in panel["summary"].items():
                self.assertEqual(summary["assignments"]["defined"], 90)
                self.assertEqual(summary["drop_source"]["defined"], 1080)
                self.assertEqual(summary["drop_group"]["defined"], 5400)
