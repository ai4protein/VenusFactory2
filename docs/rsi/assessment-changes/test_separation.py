"""Bounds with adversarial examples, exhaustive arithmetic and simulated trials."""
from copy import deepcopy
from fractions import Fraction
from itertools import product
import json
from random import Random
from unittest import TestCase

import numpy as np

import artificial_table
import check_separation
import editions as e
import paired_margins as pair
import public_scores
import range_draws as draws
import separation
from test_public_scores import demo


class Margins(TestCase):
    def test_one_manuscript(self):
        a = [(0, 3000)]
        b = [(3000, 0)]
        self.assertGreater(Fraction(max(a[0]), 10**6), pair.MARGIN)
        self.assertGreater(Fraction(max(b[0]), 10**6), pair.MARGIN)
        bound, weight = pair.certificate(a, b, 10**6)
        self.assertEqual(weight, Fraction(1, 2))
        self.assertEqual(bound, Fraction(3, 2000))
        self.assertLess(bound, pair.MARGIN)

    def test_enumerate(self):
        rng = Random(3351)
        # Compare the analytic bound with every binary outcome, including
        # ties, constant gains, negative values and optima at either endpoint.
        for _ in range(60):
            n = rng.randrange(1, 8)
            def generate():
                return [(rng.randint(-3, 5), rng.randint(-4, 3)) for _ in range(n)]
            x, y = generate(), generate()
            value, mix = pair.certificate(x, y, 7)
            def added(row, assignment):
                return Fraction(sum(row[i][bit] for i, bit in enumerate(assignment)), 7)
            outcomes = [(added(x, z), added(y, z)) for z in product((0, 1), repeat=n)]
            self.assertLessEqual(max(min(v) for v in outcomes), value)
            self.assertEqual(value, max(a*mix + (1-mix)*b for a, b in outcomes))
            best = []
            for j in range(25):
                w = Fraction(j, 24)
                best.append(max(a*w + b*(1-w) for a, b in outcomes))
            self.assertLessEqual(value, min(best))

    def test_probability_extremes(self):
        a = np.arange(297, dtype=np.int64) - 93
        b = np.array([v % 9 + 1 for v in range(len(a))], dtype=np.int64)
        order = sorted(Fraction(int(x), int(y)*draws.UNITS) for x, y in zip(a, b, strict=True))
        for d in (40, 80):
            for j, result in zip((1, d-1), draws.interval(a, b, d), strict=True):
                k, m = divmod(j*(len(a)-1), d)
                self.assertEqual(result, (order[k]*(d-m) + order[k+1]*m)/d)

    def test_boundary(self):
        n = np.full(50, 230, dtype=np.int64)
        threshold = 230 * draws.UNITS // 500
        for v in (0, threshold, -threshold, threshold-1):
            result = np.full((50, 2), v, dtype=np.int64)
            edge = [[v//230]*2]*230
            edge[0] = [v//230 + (v % 230)]*2
            def can(rule):
                return separation.enclose((n, result), edge, rule)["remaining"]
            self.assertEqual(can("margin")["planned"], v >= threshold)
            self.assertEqual(can("preserve")["planned"], v > -threshold)
            self.assertEqual(can("difference")["negative"], v <= -threshold)
            self.assertEqual(can("positive")["planned"], v > 0)

    def test_shared_label(self):
        # Opposite slopes for two writers on a single article cancel.
        cube = np.zeros((12, 230, 1, 2), dtype=np.int64)
        cube[0, 0, 0, :] = [6, -6]
        cube[1, 0, 0, :] = [-6, 6]
        groups = [i%22 for i in range(230)]
        computed = draws.primary(cube, groups, 120)
        draws.verify(cube, groups, computed, 120)
        self.assertEqual(cube.sum(axis=0).max(), 0)
        self.assertEqual(cube.max(axis=-1).sum(), 12)
        computed[1][3, 0, 0] -= 1
        self.assertRaises(ValueError, draws.verify, cube, groups, computed, 120)


def exercise(replicates):
    data, moves, sample = demo()
    first, _, months, _, _, _ = artificial_table.archive()
    tests = separation.comparisons()
    pieces = np.stack([separation.effects(row, tests) for row in first], axis=1)
    cube = pieces[:, np.arange(230) % 4]
    bounds = separation.calculate(cube, months, tests, replicates)
    records = public_scores.reproduce(data, moves, sample, draws=replicates)
    summary = json.loads(records["statistics.json"])
    return bounds, summary


class VerifiedForecasts(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bounds, cls.report = exercise(167)

    def test_realizable(self):
        report = self.report
        bounds = json.loads(e.pack(self.bounds))
        self.assertEqual(check_separation.compare(bounds, report), 50)
        self.assertEqual(bounds["pairs"]["joint"]["pairs"], 325)
        for key in ("learning", "credit", "procedure", "decisions", "order", "joint"):
            self.assertIn(key, bounds["exclusions"])

    def test_corrupt(self):
        for name in ("point", "lower", "upper"):
            bounds = deepcopy(self.bounds)
            bounds["tests"]["J.G5-G1"][name] = [[7, 1], [8, 1]]
            self.assertRaisesRegex(ValueError, "J.G5-G1", check_separation.compare, bounds, self.report)
        bad = deepcopy(self.bounds)
        bad["pairs"]["learning"]["upper"] = [-6, 1]
        self.assertRaisesRegex(ValueError, "learning", check_separation.compare, bad, self.report)
