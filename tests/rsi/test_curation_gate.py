"""Synthetic checks for matched, delayed three-way curation decisions."""
from copy import deepcopy
from dataclasses import FrozenInstanceError
from fractions import Fraction as Q
from itertools import permutations, product
import json
from unittest import TestCase

from agent.scientist.evidence_lab.curation_gate import Gate, features


def losses(*percent):
    return [v*10000 for v in percent]


def past():
    return [
        [losses(60, 40, 60), losses(50, 80, 20)],
        [losses(40, 20, 20), losses(80, 50, 70)],
        [losses(10, 20, 30), losses(70, 30, 50)],
        [losses(90, 60, 10), losses(40, 60, 90)],
    ]


class FeatureTests(TestCase):
    def test_hand_calculation_for_all_fields(self):
        result = features(losses(60, 30, 30), past())
        # Matching adoption rows have audit gains (-30,30), (30,10) and
        # screen gains (20,0), (20,20) in percentage points.
        self.assertEqual(result, dict(
            h=Q(3, 5), a=Q(3, 10), r=Q(3, 10), x=Q(3, 10), y=Q(3, 10), w=1, n=2,
            ma=0, mr=Q(1, 5), ba=Q(-1, 5), br=Q(1, 10),
            ga=Q(1, 20), gr=Q(1, 40), ua=Q(-1, 10), ur=Q(-7, 40),
            ea=Q(3, 20), er=0, fa=0, fr=Q(3, 10)))
        self.assertTrue(all(type(v) is Q for v in result.values()))

    def test_missed_change_is_relative_to_the_original_winner(self):
        hold = features(losses(1, 1, 1), past())
        self.assertEqual((hold["w"], hold["n"]), (0, 1))
        self.assertEqual((hold["fa"], hold["fr"]), (Q(2, 5), Q(1, 5)))
        self.assertEqual((hold["ea"], hold["er"]), (0, 0))
        revert = features(losses(90, 80, 10), past())
        self.assertEqual((revert["w"], revert["n"]), (2, 1))
        # Adoption still loses to hold, but would save 30 points over reversion.
        self.assertEqual((revert["ma"], revert["fa"]), (Q(-1, 5), Q(3, 10)))
        self.assertEqual((revert["er"], revert["ea"], revert["fr"]), (Q(1, 2), 0, 0))

    def test_empty_strata_and_exact_millionths(self):
        row = [1, 0, 1000000]
        cold = features(row, [])
        self.assertEqual((cold["x"], cold["y"]), (Q(1, 1000000), Q(-999999, 1000000)))
        for key in ("n", "ma", "mr", "ba", "br", "ea", "er", "fa", "fr", "ga", "gr", "ua", "ur"):
            self.assertEqual(cold[key], 0)
        unmatched = features(row, past()[2:])
        for key in ("n", "ma", "mr", "ba", "br", "ea", "er", "fa", "fr"):
            self.assertEqual(unmatched[key], 0)
        self.assertEqual((unmatched["ga"], unmatched["gr"]), (Q(1, 10), Q(-3, 20)))
        tie = features(row, [[row, [17, 17, 17]]])
        self.assertEqual(tie["ea"] + tie["fr"], 0)

    def test_history_order_and_input_isolation(self):
        history = past()
        saved = deepcopy(history)
        screen = losses(40, 20, 30)
        expected = features(screen, history)
        for order in permutations(history):
            self.assertEqual(features(screen, list(order)), expected)
        gate = Gate(dict(adopt="ma", revert="mr"))
        before = gate.choose(screen, [])
        self.assertEqual(gate.choose(screen, history), 2)
        self.assertEqual(before, 0)
        self.assertEqual(gate.choose(screen, []), before)
        self.assertEqual(history, saved)
        self.assertEqual(screen, losses(40, 20, 30))
        with self.assertRaises(TypeError):
            gate.choose(screen, history, audit=losses(1, 2, 3))

    def test_invalid_screen_and_history_shapes(self):
        row = [10, 20, 30]
        bad = (None, (), tuple(row), [], row[:2], row+[4], [True, 0, 0], [0, 1.0, 0],
               [0, 0, -1], [1000001, 0, 1], [0, Q(1), 0], ["0", 1, 2])
        for item in bad:
            with self.assertRaises(ValueError):
                features(item, [])
            for pair in ([row, item], [item, row]):
                with self.assertRaises(ValueError):
                    features(row, [pair])
        for history in (None, (), [(row, row)], [[row]], [[row, row, row]], [None], [row, row]):
            with self.assertRaises(ValueError):
                Gate(dict(adopt=0, revert=0)).choose(row, history)


class GateTests(TestCase):
    def test_screen_baseline_ties_and_score_order(self):
        gate = Gate(dict(adopt="x", revert="y"))
        for triple in product((0, 1, 1000000), repeat=3):
            screen = list(triple)
            winner = screen.index(min(screen))
            self.assertEqual(features(screen, [])["w"], winner)
            self.assertEqual(gate.choose(screen, past()), winner)
            self.assertIs(type(gate.choose(screen, [])), int)
        for a, r, expected in ((0, 0, 0), (-1, 0, 0), (1, 1, 1), (1, 2, 2), (-2, -1, 0)):
            self.assertEqual(Gate(dict(adopt=a, revert=r)).choose([0, 0, 0], []), expected)

    def test_round_trip_and_immutable_expression_trees(self):
        data = dict(adopt=["ifpos", "n", ["add", "ba", "x"], 0.000001],
                    revert=["sub", "fr", "er"])
        gate = Gate.parse(json.dumps(data))
        self.assertEqual(gate.to_data(), data)
        self.assertEqual(Gate(data), gate)
        data["adopt"].pop()
        gate.to_data()["revert"].clear()
        self.assertEqual(gate.choose(losses(60, 30, 30), past()), 2)
        self.assertEqual(Gate.parse(json.dumps(gate.to_data())), gate)
        with self.assertRaises(FrozenInstanceError):
            gate.adopt = 0

    def test_no_external_names_or_ambiguous_json(self):
        for data in (None, [], {}, {"adopt": 1}, {"adopt": 1, "revert": 0, "hold": 0}):
            with self.assertRaises(ValueError):
                Gate(data)
        for bad in ("audit", "z", "offer", "restore", "trial_delta", "rate", "line",
                    8.000001, -9, 0.0000001, True, Q(1), [], ["pow", 2, 3], ["abs", 1, 2],
                    ["ifpos", 1, 0, "future"], ["add", 1], ("abs", 1)):
            with self.assertRaises(ValueError):
                Gate(dict(adopt=bad, revert=0))
            with self.assertRaises(ValueError):
                Gate(dict(adopt=1, revert=bad))
        for text in ('{"adopt":1,"adopt":2,"revert":0}', '{"adopt":NaN,"revert":0}',
                     '{"adopt":1.0000000000000000001,"revert":0}', '{"adopt":1e-7,"revert":0}',
                     '[]', '', ' '*8001, {}):
            with self.assertRaises(ValueError):
                Gate.parse(text)

    def test_expression_limits_and_arithmetic(self):
        def tree(n):
            return "h" if n == 1 else ["add", tree(n//2), tree(n-n//2)]
        full = ["abs", tree(24)]
        Gate(dict(adopt=full, revert=full))
        with self.assertRaises(ValueError):
            Gate(dict(adopt=tree(25), revert=0))
        deep = 1
        for _ in range(7):
            deep = ["abs", deep]
        Gate(dict(adopt=0, revert=deep))
        with self.assertRaises(ValueError):
            Gate(dict(adopt=1, revert=["abs", deep]))
        screen = [0, 0, 0]
        tiny = ["div", 1, ["div", 0.000001, 2]]
        self.assertEqual(Gate(dict(adopt=tiny, revert=0)).choose(screen, []), 0)
        # Both positive scores clip to 32. The first action wins that tie.
        self.assertEqual(Gate(dict(adopt=["mul", 8, 8], revert=["div", 1, 0.000001]))
                         .choose(screen, []), 1)
