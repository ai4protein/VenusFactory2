"""Small full enumerations independent of the analytical family deletion routine."""
from __future__ import annotations

from collections import Counter
from itertools import permutations
from statistics import mean
import unittest

from scripts.evidence_lab import score_screening as evaluation


def brute_force(rows, rule):
    decisions, events = Counter(), Counter()
    regrets = []
    for parent, proposal in permutations(range(len(rows[0])), 2):
        for gate, audit, hold in permutations(rows, 3):
            g, a, h = [10000*(r[proposal]-r[parent]) for r in (gate, audit, hold)]
            if rule == "accept":
                name = "accept"
            elif rule == "reject" or g <= rule["gate"] + 1e-9:
                name = "reject"
            elif g * (rule["carry"]/100) + a * (1-rule["carry"]/100) > rule["audit"] + 1e-9:
                name = "accept"
            else:
                name = "rollback"
            loss = max(0., -h if name == "accept" else h)
            regrets.append(loss/10000)
            decisions[name] += 1
            if not h:
                events["tie"] += 1
            elif not loss:
                events["correct"] += 1
            else:
                events["false_" + name] += 1
    return mean(regrets), decisions, events


class TestTournament(unittest.TestCase):
    rows = [[0.5, 0.6, 1], [0.2, 0.8, 0.9], [1, 0.8, 0.8], [0.3, 0.25, 0.7],
            [0, 1, 0.4], [0, 1, 0.4]]

    def test_brute_force_all_roles(self):
        for rule in ("accept", "reject", dict(gate=0, audit=0, carry=0),
                     dict(gate=-750, audit=450, carry=41), dict(gate=50, audit=-250, carry=100)):
            result = evaluation.compare(self.rows, rule)
            value, actions, events = brute_force(self.rows, rule)
            self.assertEqual(actions, result["actions"])
            self.assertEqual(events, result["events"])
            self.assertAlmostEqual(value, result["regret"][0], places=12)
            for i in range(len(self.rows)):
                value = brute_force(self.rows[:i] + self.rows[i+1:], rule)[0]
                self.assertAlmostEqual(value, result["regret"][i+1], places=12)

    def test_symmetric_passive(self):
        a = evaluation.compare(self.rows, "accept")
        b = evaluation.compare(self.rows, "reject")
        for x, y in zip(a["regret"], b["regret"]):
            self.assertAlmostEqual(x, y)

    def test_no_variation(self):
        values = [evaluation.delete_means([.45]*10)]*6
        delta = evaluation.stats(evaluation.contrast((1, values), (-1, values)), primary=True)
        self.assertEqual(delta["simultaneous"], [0., 0.])
        self.assertEqual(delta["chain_se"], 0.)
        self.assertEqual(delta["family_se"], 0.)

    def test_jackknife_scaling(self):
        values = [evaluation.delete_means([(i+j)/100 for i in range(10)]) for j in range(6)]
        result = evaluation.stats(values, primary=True)
        self.assertAlmostEqual(result["pp"], 7)
        self.assertAlmostEqual(result["family_se"]**2, 11/12)
        self.assertAlmostEqual(result["chain_se"]**2, 7/12)
        self.assertAlmostEqual(result["se"]**2, 1.5)
        self.assertLess(result["simultaneous"][0], result["ci95"][0])
        self.assertGreater(result["simultaneous"][1], result["ci95"][1])

    def test_small_sample(self):
        with self.assertRaises(ValueError):
            evaluation.compare(self.rows[:3], "accept")
        with self.assertRaises(ValueError):
            evaluation.stats([[0]*7]*5)
