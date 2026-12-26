"""Counterfactual checks on small, fully enumerable literature decisions."""
from collections import Counter
from fractions import Fraction
from itertools import combinations, product
from random import Random
import unittest

from scripts.evidence_lab import withdrawal_value as study


def rule(gate=-10001, carry=0, cutoff=0):
    return {"gate": gate, "carry": carry, "cuts": [cutoff]*9}


class TestAudit(unittest.TestCase):
    def test_history_thresholds_against_exhaustive_weighted_search(self):
        sampler = Random(21)
        for _ in range(100):
            cases = Counter(tuple(sampler.randrange(-4, 5) for _ in range(3)) for _ in range(25))
            gate = sampler.randrange(-4, 5)
            x_cut, xy_cut, use = study.fit(rule(gate), cases)
            past = [(x, y, z) for x, y, z in cases.elements() if x > gate]
            for score, fitted in ((lambda x, y: x, x_cut), (lambda x, y: x+y, xy_cut)):
                thresholds = sorted({score(x, y) for x, y, _ in past})

                def loss(cut):
                    return sum(z for x, y, z in past if cut is not None and score(x, y) <= cut)

                self.assertEqual(fitted, min([None, *thresholds], key=loss))
            self.assertEqual(use, sum(z for _, y, z in past if y <= 0) < 0)

    def test_gate_is_applied_once(self):
        meta, direct = rule(0, cutoff=9), rule(7, cutoff=-1)
        results, counters = study.assess(meta, direct, (None, None, False), {(1, 2, 7): 4})
        self.assertEqual([results[k] for k in ("dd", "dm", "md", "mm")], [36, 36, 0, 28])
        self.assertEqual(counters["lost"], 28)
        self.assertEqual(counters["changed"], 4)
        self.assertEqual(results["permit"], results["continue"])

    def test_rejections_cannot_be_reopened(self):
        cases = Counter({(0, 5, 1): 2, (-3, 1, 4): 9})
        fitted = study.fit(rule(0), cases)
        self.assertEqual(fitted, (None, None, False))
        costs, counts = study.assess(rule(0), rule(), fitted, cases)
        self.assertEqual(counts["tried"], 0)
        self.assertEqual(costs["all"], 0)
        for method in ("mm", "md", "matched", "continue", "x", "xy", "permit"):
            self.assertEqual(costs[method], 57)

    def test_matched_expectation_by_exhaustive_randomization(self):
        examples = {(1, -1, -3): 2, (1, 1, 13): 1, (5, 0, 3): 1, (5, 6, 7): 2,
                    (-1, 0, 111): 7}
        costs, counts = study.assess(rule(0), rule(), (None, None, True), examples)
        draws = [sum(a)+sum(b) for a, b in product(combinations((-3, -3, 13), 2),
                                                   combinations((3, 7, 7), 1))]
        self.assertEqual(costs["matched"]-costs["continue"], Fraction(sum(draws), len(draws)))
        self.assertEqual(counts["movable"], 6)
        self.assertEqual(costs["permit"], costs["mm"])

    def test_same_first_signal_can_hide_useful_review_information(self):
        cases = {(1, -5, -2): 1, (1, 5, 2): 1}
        fixed = rule(0)
        self.assertEqual(study.fit(fixed, cases), (None, -4, True))
        costs, _ = study.assess(fixed, fixed, study.fit(fixed, cases), cases)
        # Five points of initial harm are sunk before either terminal choice.
        self.assertEqual(costs["xy"], 5)
        self.assertEqual(costs["x"], 7)
        self.assertEqual(costs["matched"], 7)

    def test_terminal_labels_only_change_scoring(self):
        fixed = rule(0)
        fitted = study.fit(fixed, {(1, 2, -8): 1})
        rows = [study.assess(fixed, fixed, fitted, {(1, 2, z): 2}) for z in (-9, 9)]
        self.assertEqual(rows[0][1], rows[1][1])
        self.assertEqual(rows[0][0]["xy"], 0)
        self.assertEqual(rows[1][0]["xy"], 18)

    def test_invalid_counts(self):
        for bad in ({}, {(1, 2, 3): 0}, {(1, 2, 3): True}, {(1, 2, 3): -1}):
            with self.assertRaises(ValueError):
                study.fit(rule(), bad)
            with self.assertRaises(ValueError):
                study.assess(rule(), rule(), (None, None, False), bad)
        with self.assertRaises(ValueError):
            study.conditional_cost([(2, 3, 9)])
