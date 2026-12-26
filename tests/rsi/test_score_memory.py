"""Synthetic decision memory panels. No retrieval data or model access."""
from copy import deepcopy
import json
from math import atan, pi, sin, sqrt
from statistics import mean, stdev
import unittest

from scripts.evidence_lab import score_memory as analysis


def panel(value=40., n=10):
    return {(a, c): [[value]*n for _ in range(6)] for a in analysis.ARMS for c in range(1, 7)}


class PairedAnalysis(unittest.TestCase):
    def test_eight_contrasts_and_post_shared_windows(self):
        risk, quality = panel(), panel(51.)
        for c in range(1, 7):
            risk["record", c] = [[v]*10 for v in (60, 30, 27, 25, 20, 15)]
            quality["record", c] = [[v]*10 for v in (45, 48, 54, 53, 52, 55)]
            risk["state", c][5] = [13]*10
            risk["replay", c][5] = [10]*10
            risk["permuted", c][5] = [17]*10
        result = analysis.score(risk, quality)
        effects = {name: stats["pp"] for name, stats in result["contrasts"].items()}
        self.assertEqual(effects, dict(risk_replay=-5, risk_permuted=2, risk_state=-2,
                                       risk_empirical=25, risk_g1=15, acceleration=5,
                                       quality_state=4, quality_g1=7))
        self.assertEqual(result["panel"]["comparisons"], 8)
        self.assertEqual(result["panel"]["triples"], 10)
        arm = result["arms"]["record"]
        self.assertEqual(arm["risk"]["adjacent_gain_pp"], [30, 3, 2, 5, 5])
        self.assertEqual(arm["risk"]["g0_to_g5_pp"], 45)
        self.assertEqual(arm["quality"]["adjacent_gain_pp"], [3, 6, -1, -1, 3])
        self.assertEqual(arm["quality"]["g0_to_g5_pp"], 10)
        self.assertEqual(arm["quality"]["trajectory"], [45, 48, 54, 53, 52, 55])
        for name, effect in effects.items():
            stats = result["contrasts"][name]
            self.assertEqual(stats["se"], 0)
            self.assertEqual(stats["adjusted"], [effect, effect])

    def test_direct_deletion_and_paired_precision(self):
        risk, quality = panel(n=11), panel(n=11)
        differences = [[(i-2)*(j % 4)+(j-4)/4 for j in range(11)] for i in range(6)]
        for i, row in enumerate(differences):
            for j, d in enumerate(row):
                common = 40 + (i+j) % 7
                risk["replay", i+1][5][j] = common+d
                risk["record", i+1][5][j] = common
        result = analysis.score(risk, quality)["contrasts"]["risk_replay"]
        chain_means = list(map(mean, differences))
        triple_means = list(map(mean, zip(*differences, strict=True)))
        for observed, expected in zip(result["by_chain"], chain_means, strict=True):
            self.assertAlmostEqual(observed, expected)
        chain_se = stdev(chain_means)/sqrt(6)
        triple_se = stdev(triple_means)/sqrt(11)
        self.assertAlmostEqual(result["chain_se"], chain_se)
        self.assertAlmostEqual(result["triple_se"], triple_se)
        self.assertAlmostEqual(result["se"], sqrt(chain_se**2 + triple_se**2))
        values = sum(differences, [])
        self.assertAlmostEqual(result["pp"], mean(values))
        self.assertEqual(result["paired"], dict(wins=sum(x > 0 for x in values),
                                               losses=sum(x < 0 for x in values),
                                               ties=values.count(0)))
        # Recompute each omission using the retained observations only.
        omit_chain = [mean(d for i, row in enumerate(differences) if i != drop for d in row)
                      for drop in range(6)]
        omit_triple = [mean(d for row in differences for j, d in enumerate(row) if j != drop)
                       for drop in range(11)]
        for key, removed in (("leave_chain", omit_chain), ("leave_triple", omit_triple)):
            self.assertAlmostEqual(result[key][0], min(removed))
            self.assertAlmostEqual(result[key][1], max(removed))
        self.assertAlmostEqual(result["adjusted"][0], mean(values)-result["se"]*analysis.CRITICAL)
        self.assertAlmostEqual(result["adjusted"][1], mean(values)+result["se"]*analysis.CRITICAL)

    def test_student_tail_independent_check(self):
        # Substitute t=sqrt(5)*cot(theta) in the t(5) density and integrate sin(theta)^4.
        theta = atan(sqrt(5) / analysis.CRITICAL)
        p = (3*theta/8-sin(2*theta)/4+sin(4*theta)/32) / (3*pi/8)
        self.assertAlmostEqual(p, .05/(2*8), places=12)

    def test_identical_arms_serializable_and_no_mutation(self):
        risk, quality = panel(100), panel(0)
        original = deepcopy(risk)
        result = analysis.score(risk, quality)
        self.assertEqual(risk, original)
        self.assertEqual(result, json.loads(json.dumps(result, allow_nan=False)))
        self.assertEqual(result, analysis.score(dict(reversed(list(risk.items()))), quality))
        self.assertIn(["risk_replay", "risk_g1"], result["coincident_contrasts"])
        self.assertEqual(len(result["coincident_contrasts"]), 28)
        self.assertTrue(result["warning"])
        for c in result["contrasts"].values():
            self.assertEqual(c["paired"], dict(wins=0, losses=0, ties=60))
            self.assertEqual(c["pp"], 0.)

    def test_invalid_panel(self):
        invalid = [None, {}, panel(n=9), panel(n=11)]
        key = ("record", 1)
        for bad in (True, -1, 101, "5", float("nan"), float("inf"), None):
            table = panel()
            table[key][5][3] = bad
            invalid.append(table)
        for value in (None, [], [[42]*10]*5, [[42]*10]*5 + [[42]*13], [None]*6):
            table = panel()
            table[key] = value
            invalid.append(table)
        for wrong in (("record", True), ("record", 1.), ("record", 7), ("other", 1)):
            table = panel()
            table[wrong] = table.pop(key)
            invalid.append(table)
        for i, sample in enumerate(invalid):
            with self.subTest(i=i):
                with self.assertRaises(ValueError):
                    analysis.score(sample, panel())
                with self.assertRaises(ValueError):
                    analysis.score(panel(), sample)
