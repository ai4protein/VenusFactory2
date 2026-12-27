"""Synthetic arithmetic, feedback and review checks without any stored data."""
import json
from unittest import TestCase

import numpy as np

import learning as l
from agent.scientist.evidence_lab.sequential_review import Comparison, Result, Review


U = 30240


def program(**changes):
    return l.validate(dict(l.START, **changes))


def key(n):
    return Comparison(f"{n:064x}", "a"*64, "b"*64)


def outcome(n, a, b, c, d):
    review = Review(key(n), l.policy(l.START), (a*U, b*U, c*U))
    return Result(review, d*U)


class Language(TestCase):
    def test_limits_and_canonical_identity(self):
        tree = program(base=[-100, 100]*6, pairs=[[0, 11, -100]]*12,
                       review=[[-10], [0, 10], [1, 2, -3]], cuts=[-20, 0, 20],
                       penalty=[100, 0, 1])
        text = json.dumps(dict(reversed(list(tree.items())))).ljust(8000)
        self.assertEqual(l.parse(text), tree)
        self.assertEqual(l.fingerprint(l.parse(text)), l.fingerprint(tree))
        with self.assertRaises(ValueError):
            l.parse(text+" ")
        for name in ("w", "mean", "last", "spread", "balance", "miss", "harm",
                     "back", "late", "n"):
            program(update=name)
        deep, wide = "w", "w"
        for _ in range(7):
            deep = ["abs", deep]
        for _ in range(5):
            wide = ["add", wide, wide]
        for expr in (deep, wide):
            program(update=expr)
            with self.assertRaises(ValueError):
                program(update=["neg", expr])

    def test_invalid_json_and_fields(self):
        text = json.dumps(l.START)
        for bad in (None, text.encode(), "", "{", "[]", "null", text+text,
                    '{"base": [],'+text[1:], '{"extra": 1,'+text[1:]):
            with self.subTest(value=bad), self.assertRaises(ValueError):
                l.parse(bad)
        with self.assertRaises(ValueError):
            l.parse("["*3500+"0"+"]"*3500)
        for value in (None, True, 1.0, float("inf"), float("nan"), -101, 101,
                      "future", [], {}, [1], [[]], ["abs"], ["sub", "w"],
                      ["mul", 1, 2, 3], ["pos", 1, 2], ["exec", "w"]):
            with self.subTest(update=value), self.assertRaises(ValueError):
                l.parse(json.dumps(dict(l.START, update=value)))
        for field, value in (
            ("base", [0]*11), ("base", [False]*12), ("pairs", [[0, 1, 2]]*13),
            ("pairs", [[-1, 0, 100]]), ("pairs", [[11, 12, -100]]),
            ("pairs", [[1, 1]]), ("pairs", [[1, 2, -101]]), ("pairs", [[1, 2, True]]),
            ("cuts", [0, 21, -1]), ("cuts", [0, 0, -21]), ("penalty", [0, -1, 1]),
            ("penalty", [0, 101, 1]), ("review", [[1], [1], [1, 2, 3]]),
            ("review", [[1], [0, 0], [1, 2, 3]]), ("review", [[11], [1, 1], [1, 2, 3]]),
        ):
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                l.parse(json.dumps(dict(l.START, **{field: value})))

    def test_integer_operations(self):
        for expr, expected in (
            (["abs", "w"], 37), (["neg", "w"], 37), (["mul", -99, 99], -98),
            (["mul", 99, 99], 98), (["mul", 1, -99], 0), (["max", "w", -99], -37),
            (["min", "w", 12], -37), (["pos", 0, 1, -1], -1), (["pos", 1, -2, 2], -2),
            (["sub", ["add", 80, 80], 55], 45), (["add", ["sub", -80, 80], 55], -45),
        ):
            with self.subTest(expr=expr):
                self.assertEqual(l.compute(program(update=expr)["update"], {"w": -37}), expected)
        for divisor in (0, -1):
            with self.assertRaises(ValueError):
                l.trunc(1, divisor)


class Feedback(TestCase):
    def test_column_signals_and_reset(self):
        rows = [(2, -4, 0, 80), (-1, -1, 0, 80), (-4, -1, 0, 0)]
        history = tuple((tuple(np.int64(v*U) for v in row)+(0,)*8, outcome(i, 0, 0, 0, 0))
                        for i, row in enumerate(rows))
        for name, expected in (
            ("mean", (-2, -5, 0, 100)), ("last", (-10, -2, 0, 0)),
            ("spread", (15, 7, 0, 100)), ("balance", (-33, -100, 0, 66)),
            ("n", (3, 3, 3, 3)),
        ):
            with self.subTest(signal=name):
                tree = program(base=[0]*12, update=name)
                self.assertEqual(l.weights(tree, history)[:4], expected)
                self.assertEqual(l.weights(tree, ()), (0,)*12)
        tree = program(base=[-99, 99, 7]*4, update="w")
        self.assertEqual(l.weights(tree, history), (-100, 100, 14)*4)
        self.assertEqual(l.weights(tree, history[:1]), l.weights(tree, history))

    def test_reached_errors_only(self):
        cases = [
            ((0, 1, 2, 3), (15, 0, 0, 0)),     # missed trial
            ((1, -2, 0, 0), (0, 5, 0, 0)),    # harmful trial
            ((1, -1, 1, 3), (10, 0, 0, 0)),   # missed installation
            ((2, 0, -3, 0), (0, 7, 0, 0)),    # harmful installation
            ((1, 0, -3, 3), (0, 0, 7, 0)),    # premature restoration
            ((1, 0, 0, -4), (0, 0, 0, 10)),   # missed restoration
            ((0, -6, 1, 2), (0, 0, 0, 0)),    # correct refusal, shadow only
        ]
        trees = [program(base=[0]*12, update=k) for k in ("miss", "harm", "back", "late")]
        history = []
        for i, (values, expected) in enumerate(cases):
            entry = (0,)*12, outcome(i, *values)
            history.append(entry)
            for tree, score in zip(trees, expected, strict=True):
                with self.subTest(case=i, signal=tree["update"]):
                    self.assertEqual(l.weights(tree, (entry,)), (score,)*12)
        # Four scheduled periods per offer, including correct refusals.
        for tree, score in zip(trees, (3, 1, 1, 1), strict=True):
            self.assertEqual(l.weights(tree, history), (score,)*12)

    def test_pool_before_truncation(self):
        rows = tuple(((k*U,)*12, outcome(n, 0, k, 0, 0)) for n, k in enumerate((1, 1, 3)))
        # floor(50/12) is four. Truncating inside each episode would give three.
        for signal in ("miss", "mean"):
            tree = program(base=[0]*12, update=signal)
            self.assertEqual(l.weights(tree, rows), (4,)*12)


class ScoresAndGates(TestCase):
    def test_product_floor_precedes_signed_weight(self):
        x = np.array([[1000]*12, [999, 781]*6, [1, 999]*6, [0]*12], dtype=np.int16)
        for sign in (1, -1):
            tree = program(base=[sign*100]*12, pairs=[[0, 1, sign*100]]*12)
            actual = l.scores(x, tree["base"], tree["pairs"])
            expected = [sign*100*(sum(r)+12*(r[0]*r[1]//1000)) for r in x.tolist()]
            self.assertEqual(actual.dtype, np.int64)
            self.assertEqual(actual.tolist(), expected)
        self.assertEqual(l.scores(x[:0], tree["base"], tree["pairs"]).shape, (0,))
        for bad in (x.astype(np.int64), x[:, :11], x[0]):
            with self.assertRaises(ValueError):
                l.scores(bad, tree["base"], tree["pairs"])

    def test_strict_cutoffs_with_negative_coefficients(self):
        tree = program(review=[[2], [-3, 1], [0, 2, -2]], cuts=[1, -2, 3])
        policy = l.policy(tree)
        self.assertEqual(policy.cuts, (2*U, -8*U, 12*U))
        for prefix, action in (
            ((U,), "refuse"), ((U+1,), "try"),
            ((2*U, -2*U), "withdraw"), ((2*U, -2*U+1), "install"),
            ((2*U, 0, -6*U), "restore"), ((2*U, 0, -6*U-1), "retain"),
        ):
            self.assertEqual(Review(key(0), policy, prefix).action, action)

    def test_calibrated_cut_already_in_score_units(self):
        policy = l.policy(program(review=[[2], [0, 1], [0, 0, 1]], cuts=[1, 0, 0],
                                  penalty=[0]*3))
        before = Review(key(1), policy, (U, U, U))
        self.assertEqual(before.action, "refuse")
        learned = policy.calibrate((Result(before, U),))
        self.assertEqual(learned.cuts, (2*U-1, 0, 0))
        self.assertEqual(Review(key(2), learned, before.prefix).action, "retain")
        self.assertEqual(policy.cuts, (2*U, 0, 0))
