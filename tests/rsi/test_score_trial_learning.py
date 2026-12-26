"""Synthetic crossed panels for trial learning. No model or data access."""
from copy import deepcopy
import json
from math import atan, pi, sin, sqrt
from statistics import mean, stdev
import unittest

from scripts.evidence_lab import score_trial_learning as analysis


def panel(value=40., n=3):
    return {(a, c): [[value]*n for _ in range(6)]
            for a in ("record", "shuffled", "state", "empirical", "zero", "keep", "trial_all")
            for c in range(1, 7)}


class TrialLearning(unittest.TestCase):
    def test_two_outcomes_eight_contrasts_and_relative_acceleration(self):
        p, d = panel(), panel(13)
        for c in range(1, 7):
            for arm, trajectory in {
                "record": (55, 50, 44, 40, 33, 20),
                "shuffled": (55, 50, 49, 48, 33, 21),
                "state": (55, 50, 40, 35, 27, 18),
            }.items():
                p[arm, c] = [[x]*3 for x in trajectory]
            p["empirical", c][5] = [24]*3
            p["zero", c][5] = [23]*3
            d["zero", c][5] = [11]*3
        out = analysis.score(p, d)
        expected = dict(end_shuffled=1, end_state=-2, end_empirical=4, end_zero=3,
                        end_g1=30, accel_state=8, accel_shuffled=-15, direct_zero=-2)
        self.assertEqual({k: v["pp"] for k, v in out["contrasts"].items()}, expected)
        self.assertEqual(out["panel"], dict(chains=6, topics=3, comparisons=8, df=5,
                                           familywise_alpha=.05, critical_t=analysis.CRITICAL))
        for k, effect in expected.items():
            result = out["contrasts"][k]
            self.assertEqual(result["adjusted"], [effect]*2)
            self.assertEqual(result["se"], 0)
        r = out["arms"]["record"]["primary"]
        self.assertEqual(r["trajectory"], [55, 50, 44, 40, 33, 20])
        self.assertEqual(r["adjacent_gain_pp"], [5, 6, 4, 7, 13])
        self.assertEqual(r["g0_to_g5_pp"], 35)
        self.assertEqual(r["g1_to_g5_pp"], 30)
        self.assertEqual(r["early_gain_pp"], 10)
        self.assertEqual(r["late_gain_pp"], 20)
        self.assertEqual(r["acceleration_pp"], 10)
        # Record ends ahead of shuffled, yet the latter speeds up more.
        self.assertEqual(out["arms"]["shuffled"]["primary"]["acceleration_pp"], 25)
        self.assertEqual(out["arms"]["zero"]["direct"]["trajectory"], [13]*5+[11])
        self.assertEqual(set(out["arms"]), {arm for arm, _ in p})

    def test_cellwise_differences_uncertainty_and_all_deletions(self):
        p, d = panel(n=7), panel(n=7)
        deltas = [[(i-2)*(j % 3)+(j-3)/4 for j in range(7)] for i in range(6)]
        for i, row in enumerate(deltas):
            c = i+1
            for a in ("record", "state", "shuffled"):
                p[a, c][1] = [42+c]*7
            for j, change in enumerate(row):
                common = 30+c+j
                p["record", c][3][j] = common+change/2
                p["state", c][3][j] = common
                p["record", c][5][j] = p["state", c][5][j] = 25+c
                d["zero", c][5][j] = common+change
                d["record", c][5][j] = common
        out = analysis.score(p, d)
        result = out["contrasts"]["accel_state"]
        self.assertEqual(result, out["contrasts"]["direct_zero"])
        self.assertIn(["accel_state", "direct_zero"], out["coincident_contrasts"])
        self.assertEqual(out["arms"]["state"]["primary"]["by_chain"],
                         [[40, 42+c, 40, 33+c, 40, 25+c] for c in range(1, 7)])
        paths = list(map(mean, deltas))
        topics = list(map(mean, zip(*deltas, strict=True)))
        for key, means in (("chain", paths), ("topic", topics)):
            for observed, actual in zip(result["by_"+key], means, strict=True):
                self.assertAlmostEqual(observed, actual)
            self.assertAlmostEqual(result[key+"_se"], stdev(means)/sqrt(len(means)))
        chain = [mean(x for i, row in enumerate(deltas) if i != omit for x in row)
                 for omit in range(6)]
        topic = [mean(x for row in deltas for j, x in enumerate(row) if j != omit)
                 for omit in range(7)]
        for k, deletion in (("leave_chain", chain), ("leave_topic", topic)):
            self.assertAlmostEqual(result[k][0], min(deletion))
            self.assertAlmostEqual(result[k][1], max(deletion))
        cells = sum(deltas, [])
        point = mean(cells)
        se = sqrt(stdev(paths)**2/6 + stdev(topics)**2/7)
        self.assertAlmostEqual(result["pp"], point)
        self.assertAlmostEqual(result["se"], se)
        self.assertAlmostEqual(result["adjusted"][0], point-analysis.CRITICAL*se)
        self.assertAlmostEqual(result["adjusted"][1], point+analysis.CRITICAL*se)
        self.assertEqual(result["paired"], dict(wins=sum(x > 0 for x in cells),
                                                losses=sum(x < 0 for x in cells),
                                                ties=cells.count(0)))

    def test_two_topics_boundaries_and_deterministic_json(self):
        p, d = panel(100, 2), panel(0, 2)
        originals = deepcopy((p, d))
        out = analysis.score(p, d)
        self.assertEqual((p, d), originals)
        self.assertEqual(out, json.loads(json.dumps(out, allow_nan=False)))
        self.assertEqual(out, analysis.score(dict(reversed(list(p.items()))), d))
        self.assertEqual(len(out["coincident_contrasts"]), 28)
        for effect in out["contrasts"].values():
            self.assertEqual(effect["paired"], dict(wins=0, losses=0, ties=12))
            self.assertEqual(effect["leave_topic"], [0, 0])
        p["zero", 1][5] = [94, 88]
        self.assertEqual(analysis.score(p, d)["contrasts"]["end_zero"]["leave_topic"],
                         [-2, -1])

    def test_student_tail(self):
        # t = sqrt(5)*cot(theta) transforms the t(5) tail to a sin^4 integral.
        theta = atan(sqrt(5)/analysis.CRITICAL)
        tail = (3*theta/8 - sin(2*theta)/4 + sin(4*theta)/32)/(3*pi/8)
        self.assertAlmostEqual(tail, .05/(2*8), places=12)

    def test_shared_checkpoints_are_paired_by_topic(self):
        for arm in ("state", "shuffled"):
            for g in (0, 1):
                p = panel()
                p[arm, 6][g] = [39, 40, 41]  # Equal means do not suffice.
                for args in ((p, panel()), (panel(), p)):
                    with self.subTest(arm=arm, g=g), self.assertRaisesRegex(ValueError, f"G{g}"):
                        analysis.score(*args)

    def test_invalid_loss_and_panel(self):
        bad = [None, [], {}, panel(n=1), panel(n=4)]
        key = ("trial_all", 1)
        for value in (True, "1", None, -1, 101, float("nan"), float("inf"), float("-inf")):
            p = panel()
            p[key][4][1] = value
            bad.append(p)
        for value in (None, [[4]*3]*5, [[4]*3]*5+[[4]*2], [None]*6, [1]*6):
            p = panel()
            p[key] = value
            bad.append(p)
        for wrong in (("trial_all", True), ("trial_all", 1.), ("trial_all", 7), ("other", 1)):
            p = panel()
            p[wrong] = p.pop(key)
            bad.append(p)
        for i, table in enumerate(bad):
            with self.subTest(i=i):
                for args in ((panel(), table), (table, panel())):
                    with self.assertRaises(ValueError):
                        analysis.score(*args)
