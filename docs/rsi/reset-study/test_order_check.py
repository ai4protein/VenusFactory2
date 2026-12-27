"""Synthetic checks for exhaustive assignment enumeration and scalar counting."""
from collections import Counter
from itertools import permutations
from unittest import TestCase

import check_order as order


class OrderCheck(TestCase):
    def test_exhaustive_without_within_pair_order(self):
        def canonical(p):
            return tuple(i for j in (0, 2, 4) for i in sorted(p[j:j+2]))
        oracle = Counter(map(canonical, permutations(range(6))))
        self.assertEqual(len(order.ORDERS), 90)
        self.assertEqual(set(oracle), set(order.ORDERS))
        self.assertEqual(set(oracle.values()), {8})

    def test_equal_thresholds_and_dependent_decisions(self):
        check = order._lookup([2, -3, 2, 0, 9])
        self.assertEqual(check(2), 0b01010)
        self.assertEqual(check(3), 0b01111)
        # Correct terminal labels in the first cell make continuation worthwhile.
        # A refused trial must still earn nothing, even with that continuation.
        data = [order.Example("one", -2, 4, (30, 2), 1, 3),
                order.Example("two", 1, -2, (-8, -3), 2, 1)]
        vote = order._voter([None, data], True)
        self.assertEqual(vote(-3, 4, 1, 3), (0, 0))
        self.assertEqual(vote(-2, 4, 1, 3), (2, 2))
        self.assertEqual(vote(-2, 4, 0, 3), (0, 0))
        self.assertEqual(vote(4, -2, 2, 1), (3, 1))
        self.assertEqual(vote(4, -2, 2, 0), (3, 3))

    def test_weighted_mean_and_loss_by_reference(self):
        # One R and two identical A cases get equal source weight. All twelve
        # true-feedback updates reverse both decisions, the 192 shams never do.
        rows = [[(-2, 1, 3, 1, 2, 4)], [(2, 3, 1, 1, 2, 2)] * 2]
        aligned = (1 << 13) - 2
        other = ((1 << 205) - 1) ^ aligned

        def vote(a, b, x, y):
            mask = aligned if a <= 0 else other
            return mask, mask

        scores = order._score(rows, {"test": vote}, tuple(range(6)))
        report = order._summarize([scores])
        self.assertEqual(report["reference"], 5 / 400_000)
        control = report["test"]
        self.assertEqual(control["U"], 2 / 400_000)
        self.assertEqual(control["P"], 0)
        self.assertEqual(control["D"], control["U"])
        self.assertEqual(control["Z"], 0)
        self.assertEqual(control["corrected"], dict(R=3/400_000, W=0, A=0))
        self.assertEqual(control["introduced"], dict(R=0, W=0, A=2/400_000))

    def test_averaging_invariant_to_journal_labels(self):
        data = [order.Example("a", -3, 5, (10, 15), 1, 3)]
        voter = order._voter([None]+[data]*204, False)
        values = (4, -2, 3, 0, -7, 5)

        def run(row):
            return order._summarize([order._score([[row]], {"test": voter}, allocation)
                                     for allocation in order.ORDERS])

        self.assertEqual(run(values), run(values[::-1]))
