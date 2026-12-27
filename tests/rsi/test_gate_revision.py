"""Offline gate revision on synthetic, fully observed comparisons."""
from copy import deepcopy
from dataclasses import FrozenInstanceError, replace
import json
import unittest

from agent.scientist.evidence_lab.gate_revision import Revision
from agent.scientist.evidence_lab.sequential_review import (
    Comparison, Policy, Result, Review,
)


def observation(i, a, b, c, d, policy=Policy()):
    key = Comparison(f"{i:064x}", "a"*64, "b"*64)
    return Result(Review(key, policy, (a, b, c)), d)


def repeat(expr):
    return Revision.from_json(json.dumps([expr]*3))


# Each row incurs just one of the six reached errors under the default policy.
CASES = (
    observation(1, 0, 1, 2, 3),
    observation(2, 1, -2, 0, 0),
    observation(3, 1, -1, 1, 3),
    observation(4, 2, 0, -3, 0),
    observation(5, 1, 0, -3, 3),
    observation(6, 1, 0, 0, -4),
)


class Signals(unittest.TestCase):
    def test_reached_costs_and_all_pair_statistics(self):
        expected = dict(n=(6, 6, 6), seen=(6, 5, 3), miss=(6, 4, 3), harm=(2, 3, 4),
                        misses=(1, 1, 1), harms=(1, 1, 1), up=(9, 9, 9),
                        down=(2, 3, 4), avg=(1, 1, 0), signal=(1, 0, 0), cross=(1, 2, -1))
        for name, cuts in expected.items():
            with self.subTest(name=name):
                self.assertEqual(repeat(name).fit(CASES), Policy(cuts=cuts))

    def test_rule_in_force_controls_reach_but_not_shadow_evidence(self):
        prior = Policy(weights=((-1,), (-1, 0), (-1, 0, 0)))
        history = (observation(1, 2, 1, -2, 4, prior),)
        self.assertEqual(repeat("seen").fit(history).cuts, (1, 0, 0))
        self.assertEqual(repeat("miss").fit(history).cuts, (3, 0, 0))
        self.assertEqual(repeat("misses").fit(history).cuts, (1, 0, 0))
        self.assertEqual(repeat("signal").fit(history).cuts, (2, 3, 1))
        self.assertEqual(repeat("up").fit(history).cuts, (3, 2, 4))
        self.assertEqual(repeat("cross").fit(history).cuts, (3, 2, 4))
        # A zero score contributes nothing to the signed cross-sum.
        self.assertEqual(repeat("cross").fit(CASES[:1]).cuts, (0, 5, 3))

    def test_all_error_corrections_move_the_expected_threshold(self):
        revision = repeat(["sub", "harm", "miss"])
        expected = [((-6, 0, 0), "retain"), ((2, 0, 0), "refuse"),
                    ((0, -4, 0), "retain"), ((0, 3, 0), "withdraw"),
                    ((0, 0, -3), "retain"), ((0, 0, 4), "restore")]
        for record, (cuts, outcome) in zip(CASES, expected, strict=True):
            with self.subTest(cuts=cuts):
                rule = revision.fit((record,))
                self.assertEqual(rule, Policy(cuts=cuts))
                revised = Result(Review(record.key, rule, record.prefix), record.follow_up)
                self.assertEqual(revised.review.action, outcome)
                self.assertGreater(revised.realized, record.realized)
                self.assertEqual(sum(revised.losses.values()), 0)

    def test_fit_uses_default_calibration_without_mutation(self):
        revision = repeat("fit")
        original = deepcopy(CASES)
        self.assertEqual(revision.fit(CASES[:1]), Policy(cuts=(-1, 0, 0)))
        for n in range(len(CASES)+1):
            history = CASES[:n]
            self.assertEqual(revision.fit(history), Policy().calibrate(history))
        self.assertEqual(revision.fit(CASES[::-1]), revision.fit(CASES))
        self.assertEqual(revision.fit(CASES[:1]), Policy(cuts=(-1, 0, 0)))
        self.assertEqual(CASES, original)

    def test_truncation_and_feature_saturation(self):
        history = (observation(i, -i, -i, -i, -i) for i in (1, 2))
        short = tuple(history)
        self.assertEqual(repeat("signal").fit(short).cuts, (-1, -3, -4))
        self.assertEqual(repeat("avg").fit(short).cuts, (-1, -1, -1))
        self.assertEqual(repeat("cross").fit(short).cuts, (3, 3, 3))
        long = tuple(observation(i, 0, 10, 10, 10) for i in range(64))
        self.assertEqual(repeat("n").fit(long).cuts, (64, 64, 64))
        self.assertEqual(repeat("misses").fit(long).cuts, (64, 0, 0))
        self.assertEqual(repeat(["sub", "miss", 60]).fit(long).cuts, (40, -60, -60))
        self.assertEqual(repeat(["sub", "up", 60]).fit(long).cuts, (40, 40, 40))
        negative = tuple(observation(i, -10, 10, 10, 10) for i in range(64))
        self.assertEqual(repeat(["add", "cross", 60]).fit(negative).cuts, (-40, 60, 100))


class Grammar(unittest.TestCase):
    def test_empty_history_and_distinct_trees(self):
        rule = Revision.from_json('[-100,["neg",7],100]')
        self.assertEqual(rule.fit(()), Policy())
        self.assertEqual(rule.fit(CASES), Policy(cuts=(-100, -7, 100)))
        self.assertEqual(rule.fit(()), Policy())
        self.assertEqual(repeat(["div", 1, 0]).fit(()), Policy())

    def test_each_operator_and_intermediate_clipping(self):
        for expr, cut in (
            (["abs", -47], 47), (["neg", 33], -33), (["mul", -5, 7], -35),
            (["min", 5, -1], -1), (["max", -10, -2], -2),
            (["div", 7, 3], 2), (["div", 7, -3], -2), (["div", -7, 3], -2),
            (["div", -7, -3], 2), (["div", -5, 0], 0), (["div", -1, 2], 0),
            (["pos", 0, 12, -5], -5), (["pos", 1, 12, -5], 12), (["pos", -1, 12, -5], -5),
            (["sub", ["add", 90, 60], 70], 30), (["add", ["sub", -71, 68], 80], -20),
            (["div", ["mul", -27, 15], 7], -14),
        ):
            with self.subTest(expr=expr):
                self.assertEqual(repeat(expr).fit(CASES), Policy(cuts=(cut,)*3))

    def test_depth_and_size_per_expression(self):
        deep, wide = "n", "n"
        for _ in range(7):
            deep = ["abs", deep]
        for _ in range(5):
            wide = ["max", wide, wide]
        for tree in (deep, wide):
            self.assertEqual(repeat(tree).fit(CASES).cuts, (6, 6, 6))
            with self.assertRaises(ValueError):
                repeat(["abs", tree])

    def test_encoded_limit_and_immutable_program(self):
        full = '[["add","miss",1],0,0]'.ljust(8000)
        program = Revision.from_json(full)
        self.assertEqual(program.expressions, (("add", "miss", 1), 0, 0))
        with self.assertRaises(FrozenInstanceError):
            program.expressions = (0, 0, 0)
        with self.assertRaises(ValueError):
            Revision.from_json(full+" ")
        with self.assertRaises(ValueError):
            Revision((["add", "miss", 1], 0, 0))

    def test_invalid_trees_and_json(self):
        for text in (None, b"[0,0,0]", "", "{", "null", "{}", "0", "[1,2]", "[1,2,3,4]",
                     "[0,0,0] []", "["*3000+"0"+"]"*3000):
            with self.assertRaises(ValueError):
                Revision.from_json(text)
        for node in (None, True, False, 1.0, float("nan"), float("inf"), 101, -101,
                     "future", "0", [], {}, [[]], [1], ["div", 2], ["abs", 1, 2],
                     ["mul"], ["pos", 1, 2], ["pos", 0, "invalid", 2],
                     ["neg", True], ["add", -101, 10], ["exec", "n"]):
            with self.subTest(node=node), self.assertRaises(ValueError):
                Revision.from_json(json.dumps([0, 0, node]))

    def test_only_distinct_complete_bounded_histories(self):
        revision = repeat(42)
        first = CASES[0]
        other = replace(first.key, proposal="c"*64)
        repeated = replace(first, review=replace(first.review, key=other))
        for invalid in (None, [], list(CASES), (None,), (first.review,), (first, repeated),
                        (first, first), ((1, 2, 3, 4),),
                        tuple(observation(i, 0, 0, 0, 0) for i in range(65))):
            with self.assertRaises(ValueError):
                revision.fit(invalid)
        for i in range(4):
            for magnitude in (-11, 11):
                values = [0]*4
                values[i] = magnitude
                with self.subTest(stage=i, value=magnitude), self.assertRaises(ValueError):
                    revision.fit((observation(1, *values),))
        self.assertEqual(revision.fit((observation(1, -10, 10, -10, 10),)).cuts, (42,)*3)


if __name__ == "__main__":
    unittest.main()
