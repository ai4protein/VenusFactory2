"""Synthetic checks for the independent interpreter. No campaign files needed."""

from fractions import Fraction as F
from itertools import product
import unittest

from independent import independent


def _run(offer, restore, rows, support=(), fixed="own"):
    return independent(dict(offer=offer, restore=restore), support, rows, fixed)


class TestIndependent(unittest.TestCase):
    def test_all_counts(self):
        def loss(p, hits):
            return sum((120 * int(j < hits) - p) ** 2 for j in range(3))

        rows = list(product(range(4), repeat=4))
        for mode in ("own", "recent", "shrink"):
            results = _run(["sub", "x", "y"], "d", rows, fixed=mode)
            for (x, y, t, z), vote in zip(rows, results, strict=True):
                r = (x + 1) * 24
                c = (x + y + 1) * 15
                q = {"own": max(x - y, 0) * 40,
                     "recent": (y + 1) * 24,
                     "shrink": (x + y + 2) * 12}[mode]
                b = min((c, q), key=lambda p: loss(p, t))
                d = loss(b, t) - loss(r, t)
                p = min((b, r), key=lambda p: loss(p, t))
                self.assertEqual(vote, dict(r=r, c=c, q=q, b=b, d=d,
                    score=F(d, 43200), restore=d > 0, prediction=p,
                    loss=loss(p, z), n=0, miss=F(0), wrong=F(0)))
                self.assertIs(type(vote["score"]), F)
                self.assertIs(type(vote["restore"]), bool)

    def test_rounding_tie_and_arithmetic(self):
        def at(offer, restore=0):
            return _run(offer, restore, [[0, 1, 1, 2]])[0]

        self.assertEqual(at(["div", 0.125, 30])["q"], 1)
        self.assertEqual(at(["div", 0.124, 30])["q"], 0)
        self.assertEqual(at(-1)["q"], 0)
        self.assertEqual(at(2)["q"], 120)
        tied = at(["div", 5, 12])
        self.assertEqual((tied["q"], tied["b"], tied["restore"]), (50, 30, False))
        self.assertEqual(at("r", ["sub", "c", "q"])["score"], F(1, 20))
        self.assertEqual(at("c", ["add", "b", "t"])["score"], F(7, 12))
        self.assertEqual(at(0, ["ifpos", 0, 1, ["abs", -2]])["score"], 2)
        self.assertEqual(at(0, ["div", -1, 0.0000009])["score"], 0)
        self.assertEqual(at(0, ["div", 0.000001, -0.000001])["score"], -1)
        expr = ["max", ["min", 1, -3], ["sub", ["mul", 8, 7], 31]]
        self.assertEqual(at(0, expr)["score"], 1)
        self.assertEqual(at(0, ["sub", -30, 5])["score"], -32)

    def test_history_uses_old_votes_and_matching_denominator(self):
        # g = 9072 - 8640*z for these x, y and q. A positive screen
        # first misses a gain, then makes a wrong return. The negative
        # screen has its own count and shares a bucket with a zero screen.
        support = [[0, 3, 0, 0], [0, 3, 2, 1], [0, 3, 1, 3]]
        targets = [[0, 3, 0, 0], [0, 3, 2, 3], [0, 3, 1, 2]]
        rule = ["add", "n", ["add", "miss", "wrong"]]
        first, other, last = _run("c", rule, targets, support)
        self.assertEqual((first["n"], other["n"], last["n"]), (2, 1, 2))
        self.assertEqual(first["miss"], F(9072, 86400))
        self.assertEqual(first["wrong"], F(16848, 86400))
        self.assertEqual(first["score"], F(23, 10))
        self.assertEqual(other["miss"], F(432, 43200))
        self.assertEqual(other["wrong"], 0)
        for key, expected in (("m", F(-9, 100)), ("rate", F(1, 2)),
                              ("bias", F(-1, 5))):
            self.assertEqual(_run("c", key, targets, support)[0]["score"], expected)
        # At x=y=0 and t=1 the offered r beats c, making d exactly zero.
        zero = _run("r", "n", [[0, 0, 1, 3]], [[0, 0, 0, 2]])[0]
        self.assertEqual((zero["d"], zero["n"]), (0, 1))

    def test_target_order_and_future_outcome(self):
        history = [[0, 3, 0, 0], [0, 3, 1, 3]]
        rows = [[0, 3, 1, z] for z in range(4)]
        out = _run("c", "miss", rows, history)
        self.assertEqual(out[::-1], _run("c", "miss", rows[::-1], history))
        self.assertEqual(len({x["loss"] for x in out}), 4)
        self.assertTrue(all(x["score"] == F(9072, 86400) for x in out))
        self.assertEqual(_run("c", "n", rows, rows * 8)[0]["n"], 32)
        with self.assertRaises(ValueError):
            _run("c", "n", rows, rows * 8 + rows[:1])


if __name__ == "__main__":
    unittest.main()
