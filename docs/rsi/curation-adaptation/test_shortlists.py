"""Known solutions for exact ridge fitting and bounded ranking inputs."""
from fractions import Fraction
from random import Random
import unittest

import shortlists as u


def flat():
    return u.Document(((0,) * 12,) * 80)


def data():
    rows = ([(0,) * 12] * 40) + ([(1000,) + (0,) * 11] * 40)
    return u.Marked.load([list(v) for v in rows], [0] * 40 + [1] * 40)


class Rankings(unittest.TestCase):
    def test_tie_order(self):
        self.assertEqual(u.shortlist(u.p.INITIAL.rank, flat()), 65535)
        self.assertEqual(u.best([4, 8, 4, 2, 4], 2), 3)

    def test_rules_and_labels(self):
        with self.assertRaises(ValueError):
            u.raw_scores(u.p.INITIAL.install, flat())
        with self.assertRaises(ValueError):
            u.flags([True] * 80)
        with self.assertRaises(ValueError):
            u.Marked(flat(), 1 << 80)
        for bad in (True, -1, 1001, 0.1, None):
            with self.assertRaises(ValueError):
                u.Document(((bad,) + (0,) * 11,) * 80)
        with self.assertRaises(ValueError):
            u.Document(((0,) * 11,) * 80)
        with self.assertRaises(ValueError):
            u.Document(((0,) * 12,) * 79)

    def test_independent_ranking(self):
        rng = Random(53)
        doc = u.Document(tuple(tuple(rng.randrange(1001) for _ in range(12)) for _ in range(80)))
        for text in ("4l 7fa 88ee -22ci", "35b 25d 20g 10i 10k", "-1h", "3ll -7g -11bd 27j"):
            ranking = u.p.Polynomial.parse("rank", text)
            expected = [ranking.score(dict(zip(u.p.FEATURE, row))) for row in doc.vectors]
            actual = u.shortlist(ranking, doc)
            self.assertEqual(u.raw_scores(ranking, doc), tuple(expected))
            for j in range(80):
                order = sum(v > expected[j] or (v == expected[j] and i < j)
                            for i, v in enumerate(expected))
                self.assertEqual((actual >> j) & 1, int(order < 16))

    def test_hit_boundaries(self):
        doc = u.Marked(flat(), u.flags(([1, 0] + [0] * 6 + [1, 1] + [0] * 6) * 5))
        z = u.support(u.p.INITIAL.rank, doc, 125)
        self.assertEqual(z.hits, (1, 2) * 5)
        self.assertEqual(z.picks, (3,) * 10)
        self.assertEqual(z.prior, 125)

    def test_priors(self):
        z = data()
        self.assertEqual(u.prior(u.p.INITIAL.rank, (z,) * 30), 0)
        self.assertEqual(u.prior(u.p.Polynomial.parse("rank", "1a"), (z,) * 30), 1000)
        partial = u.Marked(flat(), 1)
        self.assertEqual(u.prior(u.p.INITIAL.rank, (partial,) * 30), 63)
        with self.assertRaises(ValueError):
            u.prior(u.p.INITIAL.rank, (partial,) * 29)


class Controls(unittest.TestCase):
    def test_solve(self):
        self.assertEqual(u.solve([[3, 1, 4], [1, 2, 5]]), (Fraction(3, 5), Fraction(11, 5)))
        for arg in ([], [[-1, 0]], [[1, 1, 0], [1, 1, 1]], [[1]], [[True, 2]]):
            with self.assertRaises(ValueError):
                u.solve(arg)

    def test_ordinary_ridge(self):
        # Equal numbers of x=0,y=0 and x=1,y=1. N/4=600.
        z = data()
        model = u.fit((z,) * 30, False)
        self.assertEqual(model.weights[0], round(Fraction(u.SQUARE, 1202)))
        self.assertEqual(model.weights[1], round(Fraction(600 * u.SQUARE, 601)))
        self.assertEqual(set(model.weights[2:]), {0})
        self.assertEqual(u.shortlist(model, z.document), 65535 << 40)

    def test_duplicate_column_has_effective_half_penalty(self):
        z = data()
        model = u.fit((z,) * 30, True)
        w = round(Fraction(600 * u.SQUARE, 1201))
        self.assertEqual(model.weights[1], model.weights[13])
        self.assertEqual(model.weights[1], w)
        self.assertEqual(model.weights[0], round(Fraction(u.SQUARE, 2402)))
        self.assertEqual(len(model.weights), 91)
        self.assertEqual(u.shortlist(model, z.document), 65535 << 40)

    def test_intercept_and_no_hits(self):
        for observed, expected in ((0, 0), ((1 << 80) - 1, 1000000)):
            model = u.fit((u.Marked(flat(), observed),) * 30, False)
            self.assertEqual(model.weights, (expected,) + (0,) * 12)

    def test_feature_order(self):
        vals = u.terms(tuple(range(1, 13)), True)
        self.assertEqual(vals[:3], (1000000, 1000, 2000))
        self.assertEqual(vals[13:16], (1, 2, 3))
        self.assertEqual(vals[-1], 144)
        self.assertEqual(len(set(u.PRODUCTS)), 78)


if __name__ == "__main__":
    unittest.main()
