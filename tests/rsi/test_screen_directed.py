"""Directed comparisons and retrospective sensitivity checks."""
from itertools import permutations
from statistics import mean
from types import SimpleNamespace
import unittest

from scripts.evidence_lab import screen_directed as external, screen_diagnostic as diagnostic


class DirectedTest(unittest.TestCase):
    def test_all_deletions(self):
        deltas = [0, -.1, .02, .11, .07, -.005]
        rule = dict(gate=20, audit=-100, carry=40)

        def expectation(values):
            return mean(max(0, h) - (h if g > .002 and .4*g + .6*a > -.01 else 0)
                        for g, a, h in permutations(values, 3))

        result = external.directed(deltas, rule)
        self.assertAlmostEqual(result["regret"][0], expectation(deltas))
        self.assertEqual(sum(result["actions"].values()), 120)
        for i in range(6):
            self.assertAlmostEqual(result["regret"][i+1], expectation(deltas[:i]+deltas[i+1:]))

    def test_asymmetry(self):
        delta = [.1, .2, .3, -.1]
        self.assertAlmostEqual(external.directed(delta, "reject")["regret"][0], .15)
        self.assertAlmostEqual(external.directed(delta, "accept")["regret"][0], .025)
        with self.assertRaises(ValueError):
            external.directed(delta[:3], "reject")

    def test_case_coverage(self):
        row = dict(n=120, budget=24, positives=10, parent=2, proposal=1, family="r1")
        self.assertEqual(external.analyze([row], {})["excluded"], "insufficient_families_for_deletion")
        with self.assertRaises(ValueError):
            external.analyze([dict(row, proposal=11)], {})

    def test_local_counterfactual(self):
        def pair(a, b):
            return [SimpleNamespace(family=f, total=10, hits=lambda p, v=v: v if p else 2)
                    for v, f in zip((a, b), ("a", "b"))]
        item = dict(parent=0, proposal=1, generation=1, rule=dict(gate=0, audit=0, carry=0),
                    action="accept", event="correct", slot="s")
        blocks = {"g1-gate": pair(2, 3), "g1-audit": pair(3, 4), "g1-feedback": pair(1, 4)}
        result = diagnostic.explain(item, blocks, pair(1, 1))
        self.assertEqual(result["impacted_by_deletion"]["b"]["action"], "reject")
        self.assertEqual(result["external_event"], "false_accept")
        self.assertAlmostEqual(result["regret"]["observed"], .1)
        self.assertAlmostEqual(result["regret"]["keep"], 0.)
