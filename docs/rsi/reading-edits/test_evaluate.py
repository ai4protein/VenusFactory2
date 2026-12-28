import copy
from fractions import Fraction
from random import Random
import unittest
from unittest.mock import patch

import evaluate as e


def synthetic(size=3, label=None):
    rng = Random(12345)

    def pool():
        matrix = list(zip(*(rng.sample(range(8), 8) for _ in range(6))))
        return [list(row)+[rng.randrange(2) if label is None else label] for row in matrix]

    return [[ [pool() for i in range(size)] for s in range(8)] for w in range(5)]


class Future(unittest.TestCase):
    def test_slicing(self):
        panel = synthetic()
        b = e.block(panel, 2, 4)
        self.assertEqual(b.history, panel[0][4]+panel[1][4])
        self.assertEqual(b.test, panel[2][4])
        for pair in [(True, 0), (0, 4), (5, 1), (2, 8), (2, -1)]:
            with self.assertRaises(ValueError):
                e.block(panel, *pair)

    def test_different_future_does_not_change_choices(self):
        panel = synthetic()
        case = e.block(panel, 2, 0)
        control, _ = e.propose(case.history, False)
        original, actions = e.score(case.test, control)
        for group in panel[2][0]:
            for row in group:
                row[-1] = 1-row[-1]
        panel[1][1].reverse()
        amended = e.block(panel, 2, 0)
        new, _ = e.propose(amended.history, False)
        other, replay = e.score(amended.test, new)
        self.assertEqual(actions, replay)
        for i in range(7):
            for tag in control[i]:
                self.assertEqual(original["parents"][i]["hits"][tag]
                                 + other["parents"][i]["hits"][tag], 6*len(control[i][tag]))

    def test_degenerate(self):
        data = synthetic(label=1)
        with patch.object(e, "COUNT", 1), patch.dict(e.REPS, permuted=1, simulated=1):
            summary, _ = e.evaluate(data)
        table = summary["results"]
        self.assertEqual(table["eligible"], 0)
        self.assertFalse(table["passed"])
        self.assertFalse(any(table["checks"].values()))
        self.assertTrue(all(v == 2 for v in table["mean"].values()))
        self.assertEqual(table["switches"]["sets_changed"], 0)

    def test_weighted_by_stream(self):
        def build(n, count):
            return dict(n=n, parents=[dict(hits=dict(paired=count))]*7)
        rows = [build(1, 2), build(20, 0)]
        self.assertEqual(e.average(rows, range(7), "paired"), Fraction(1))
        self.assertEqual(e.average(rows, [6], "paired"), Fraction(1))

    def test_ties_preserve_counts(self):
        panel = synthetic(label=0)
        original = copy.deepcopy(panel[0][0])
        rules, meta = e.propose(panel[0][0], True)
        self.assertEqual(meta["eligible"], 0)
        self.assertEqual(meta["shifted"], [0]*32)
        self.assertEqual(panel[0][0], original)
        for j in range(7):
            self.assertEqual(rules[j]["selector"], [e.BASE[0]])
            self.assertEqual(rules[j]["supervised"], [e.EQUAL])
            self.assertEqual(rules[j]["paired"], [e.BASE[j]])

    def test_invalid_matrix(self):
        data = synthetic()[0][0][0]
        for bad in [False, 2, 0.0]:
            data[0][-1] = bad
            with self.assertRaises(ValueError):
                e.read(data)
