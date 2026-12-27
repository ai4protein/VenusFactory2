"""Synthetic grammar, arithmetic and path-order tests for correction trees."""
from fractions import Fraction as Q
import json
import unittest

import correction as c


def program(tree):
    return json.dumps({"entry": tree, "keep": 0})


def product(leaves):
    if leaves == 1:
        return "avg"
    return ["mul", product(leaves//2), product(leaves-leaves//2)]


class Grammar(unittest.TestCase):
    def test_normalization(self):
        self.assertEqual(c.START, '{"entry":0,"keep":0}')
        self.assertEqual(c.parse(c.START), {"entry": 0, "keep": 0})
        rule = c.parse('{"keep":-0.00,"entry":["ifpos",-8.0,1.2345600,1e-6]}')
        self.assertEqual(rule, dict(entry=["ifpos", -8, 1.23456, 0.000001], keep=0))
        self.assertIs(type(rule["entry"][1]), int)
        self.assertIs(type(rule["entry"][2]), float)
        self.assertIs(type(rule["keep"]), int)

    def test_reject_before_float_conversion(self):
        for literal in ["NaN", "Infinity", "-Infinity", "-8.0000000000000001",
                        "1e-50000000", "1e99999999999999999999", "1.000000000000001",
                        "0.0000001", "7"*7000]:
            with self.subTest(literal=literal[:32]), self.assertRaises(ValueError):
                c.parse('{"entry":1,"keep":'+literal+'}')

    def test_syntax(self):
        for text in [None, 0, "", "[]", "{}", " "*8000+c.START,
                     '{"entry":0,"extra":0,"keep":0}', '{"entry":0,"entry":0,"keep":0}',
                     '{"keep":1,"entry":{"x":1,"x":2}}', '{"case":0,"edit":1}',
                     '{"entry":1}', '{"entry":0,"keep":"future"}',
                     "["*3500+"0"+"]"*3500]:
            with self.assertRaises(ValueError):
                c.parse(text)
        for tree in [None, True, "1", "case", "chosen", "__import__", ["exec", 0],
                     ["add", "n"], ["abs", 1, 2], ["ifpos", 0, 1], ["ifpos", 0, {}, 0],
                     ["mul", [], 0], [[1], 0], [], -9]:
            with self.subTest(tree=tree), self.assertRaises(ValueError):
                c.parse(program(tree))
        for field in ("u", "d", "n", "avg", "mag", "under", "over", "rate", "last"):
            self.assertEqual(c.parse(program(field))["entry"], field)

    def test_depth_nodes_and_cycles(self):
        deep = "d"
        for _ in range(7):
            deep = ["abs", deep]
        c.parse(program(deep))
        with self.assertRaises(ValueError):
            c.parse(program(["abs", deep]))
        full = ["abs", product(24)]
        c.parse(json.dumps(dict(entry=full, keep=full)))
        with self.assertRaises(ValueError):
            c.parse(program(product(25)))
        cycle = ["abs"]
        cycle.append(cycle)
        for direct in [cycle, ["ifpos", 1, 0, cycle], True, 1e-7, float("nan"), 9]:
            with self.assertRaises(ValueError):
                c.decide(direct, Q(1), Q(), ())


class Decisions(unittest.TestCase):
    def test_prior_and_ties(self):
        for u in [Q(-2), Q(), Q(1, 10**50)]:
            for obs in [(), ((Q(), True), (Q(), False))]:
                for change in [-8, 8]:
                    self.assertEqual(c.decide(change, u, Q(), obs), u > 0)
            for name in ("entry", "keep"):
                self.assertEqual(c.decide(c.parse(c.START)[name], u, Q(), ((Q(-3), False),)), u > 0)
        obs = ((Q(3), True),)
        self.assertFalse(c.decide(-0.1, Q(3, 10), Q(), obs))
        self.assertTrue(c.decide(-0.1, Q(3, 10)+Q(1, 10**50), Q(), obs))
        self.assertFalse(c.decide(8, Q(-12), Q(), obs))
        self.assertTrue(c.decide(-8, Q(13), Q(), obs))

    def test_counts_and_denominators(self):
        obs = ((Q(6), False), (Q(-2), True), (Q(1), True), (Q(-1), False), (Q(), True))
        expected = dict(u=Q(-1, 3), d=Q(5, 2), n=Q(5), avg=Q(2, 5), mag=Q(1),
                        under=Q(3, 5), over=Q(1, 5), rate=Q(3, 5), last=Q())
        got = c._context(Q(-2, 3), Q(5), obs)
        self.assertEqual(got, expected)
        self.assertTrue(all(type(x) is Q for x in got.values()))
        self.assertTrue(c.decide(["sub", "under", "over"], Q(-2, 3), Q(5), obs))
        self.assertFalse(c.decide("last", Q(), Q(), obs))
        self.assertTrue(c.decide("last", Q(), Q(), obs[::-1]))

    def test_clipping_after_scale_and_full_history_after_n_cap(self):
        obs = ((Q(40), False),) + ((Q(), False),)*38 + ((Q(-40), True),)
        env = c._context(Q(-80), Q(80), obs)
        self.assertEqual(env, dict(u=-8, d=8, n=32, avg=0, mag=Q(2, 5), under=Q(1, 5),
                                   over=Q(1, 5), rate=Q(1, 40), last=-8))
        rule = ["add", ["sub", "d", 1], ["sub", "under", "over"]]
        for factor in (Q(1), Q(4, 7), Q(10**200)):
            scaled = tuple((t*factor, b) for t, b in obs)
            self.assertTrue(c.decide(rule, -factor, 4*factor, scaled))

    def test_operators_and_threshold(self):
        def value(tree):
            return c._compute(c._compile(tree), {})

        self.assertEqual(value(["sub", ["mul", 8, 8], 8]), 24)
        self.assertEqual(value(["add", ["mul", 8, -8], 8]), -24)
        self.assertEqual(value(["ifpos", 0, 8, ["abs", -7]]), 7)
        self.assertEqual(value(["ifpos", 1, ["min", 2, ["max", -1, 1]], 8]), 1)
        self.assertEqual(value(["div", 1, 0]), 0)
        self.assertEqual(value(["div", 1, ["div", -0.000001, 2]]), 0)
        self.assertEqual(value(["div", 1, -0.000001]), -32)
        self.assertEqual(value(["div", 0.000001, 0.000001]), 1)
        self.assertEqual(value(["sub", ["add", 0.1, 0.2], 0.3]), Q())

    def test_fraction_and_evidence_limits(self):
        q = Q()
        for u, d, obs in [(1.0, q, ()), (q, Q(-1), ()), (q, 0, ()), (q, q, []),
                          (q, q, ((1, True),)), (q, q, ((q, 1),)), (q, q, ([q, False],)),
                          (q, q, ((q,),)), (Q(1 << 4096), q, ()),
                          (q, q, ((Q(1, 1 << 4096), True),))]:
            with self.assertRaises(ValueError):
                c.decide(0, u, d, obs)
        obs = tuple((Q((-1)**i, (1 << 128)-2*i-1), bool(i % 2)) for i in range(20))
        self.assertTrue(c.decide(["abs", product(24)], q, q, obs))


if __name__ == "__main__":
    unittest.main()
