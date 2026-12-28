"""Synthetic checks for the bounded offline review selector."""
from dataclasses import FrozenInstanceError
import json
import unittest

from agent.scientist.evidence_lab.program_judge import FIELDS, Selector


ZERO = (0,) * 10


def rule(install, restore=0):
    return Selector({"install": install, "restore": restore})


class SelectorTests(unittest.TestCase):
    def test_order_and_direction(self):
        fields = ("a", "r", "s", "t", "w", "v", "d", "e", "x", "y")
        self.assertEqual(FIELDS, fields)
        for i, name in enumerate(fields):
            values = tuple(1 if j == i else -1_000_000 for j in range(10))
            self.assertEqual(rule(name).choose(values), 1)
            self.assertEqual(rule(0, name).choose(values), 2)
        selector = rule("a", "r")
        self.assertEqual(selector.choose(ZERO), 0)
        self.assertEqual(selector.choose((-1_000_000,) * 10), 0)
        self.assertEqual(selector.choose((1_000_000,) * 10), 1)
        self.assertEqual(selector.choose((1, 2, *ZERO[2:])), 2)

    def test_precision_and_bounds(self):
        # Final rounding of exact fractions uses ties to even.
        selector = rule(["div", "a", 2], "r")
        for a, r, action in ((1, 0, 0), (3, 2, 1), (5, 2, 1), (5, 3, 2)):
            self.assertEqual(selector.choose((a, r, *ZERO[2:])), action)
        self.assertEqual(rule(1, 8).choose(ZERO), 1)
        self.assertEqual(rule(["div", ["mul", 8, 8], 8], 5).choose(ZERO), 1)
        self.assertEqual(rule(["sub", ["mul", 8, 8], ["mul", 8, 4]]).choose(ZERO), 0)
        residual = ["sub", ["add", 0.1, 0.2], 0.3]
        self.assertEqual(rule(["ifpos", residual, 1, 0]).choose(ZERO), 0)

    def test_expressions(self):
        tree = ["max", 0, ["min", ["abs", "x"], 0.25]]
        self.assertEqual(rule(tree, 0.25).choose((*ZERO[:8], -500_000, 0)), 1)
        self.assertEqual(rule(["div", 1, 0]).choose(ZERO), 0)
        self.assertEqual(rule(["div", 1, ["div", 0.000001, 2]]).choose(ZERO), 0)
        self.assertEqual(rule(["div", -1, -0.000001]).choose(ZERO), 1)

    def test_decode_and_detached_export(self):
        data = dict(install="a", restore=["sub", "r", 0.125])
        selector = rule(data["install"], data["restore"])
        self.assertEqual(selector, Selector.decode(
            dict(install=" a ", restore='["sub","r",0.125]', extra="ignored")))
        self.assertEqual(selector, Selector.decode(
            dict(install='"a"', restore='["sub","r",125e-3]')))
        self.assertEqual(selector, Selector(json.loads(json.dumps(selector.export()))))
        data["restore"][1] = "y"
        selector.export()["restore"][2] = 5
        self.assertEqual(selector.export()["restore"], ["sub", "r", 0.125])
        with self.assertRaises(FrozenInstanceError):
            selector.install = "x"

    def test_text_errors(self):
        for text in ("", " ", 1, None, "a" + " " * 2400, "theta", "true", "NaN",
                     "1e-7", "8.0000000000000001", '{"a":1,"a":2}', '["abs",1,2]',
                     "[" * 1100 + "1" + "]" * 1100):
            with self.subTest(text=str(text)[:15]), self.assertRaises(ValueError):
                Selector.decode(dict(install="a", restore=text))
        for fields in (None, [], {}, dict(restore="x")):
            with self.assertRaises(ValueError):
                Selector.decode(fields)

    def test_raw_errors(self):
        for obj in (None, [], {}, dict(install=1), dict(install=1, restore=1, keep=1)):
            with self.assertRaises(ValueError):
                Selector(obj)
        for expr in (True, None, "1", "unknown", [], {}, ("abs", "a"), ["pow", 1, 2],
                     ["ifpos", "a", 0], -9, 0.0000001, float("inf"), float("nan")):
            with self.subTest(expr=expr), self.assertRaises(ValueError):
                rule(expr)

    def test_independent_tree_limits(self):
        depth = 0
        for _ in range(7):
            depth = ["abs", depth]
        rule(depth)
        with self.assertRaises(ValueError):
            rule(["abs", depth])
        tree = 1
        for _ in range(4):
            tree = ["add", tree, tree]
        # Two full binary trees of 31 and 15 nodes plus two operators.
        size = ["abs", ["add", tree, tree[1]]]
        rule(size, size)
        with self.assertRaises(ValueError):
            rule(["abs", size])

    def test_feature_errors(self):
        for values in (None, list(ZERO), ZERO[:-1], ZERO + (0,), (1.0,) * 10,
                       (False, *ZERO[1:]), (*ZERO[1:], -1_000_001), (1_000_001,) * 10):
            with self.assertRaises(ValueError):
                rule(1).choose(values)


if __name__ == "__main__":
    unittest.main()
