"""Synthetic checks for ranking baselines. No article or outcome files."""
from fractions import Fraction as Q
from unittest import TestCase

import numpy as np

from baselines import fit, raw_scores, select
from features import Table, take


def example(rows, positive=()):
    raw = np.zeros((len(rows), 12), dtype=np.int64)
    for i, row in enumerate(rows):
        raw[i, :len(row)] = row
    ids = tuple(range(501, 501 + len(rows)))
    return Table(ids, raw), frozenset(ids[i] for i in positive)


def two_columns(groups):
    """Independent centered covariance solution for two nonzero predictors."""
    rows = []
    for table, hidden in groups:
        if not table.items:
            continue
        peaks = [max(1, max(map(int, table.raw[:, j]))) for j in range(2)]
        for item, row in zip(table.items, table.raw, strict=True):
            x, y = (Q(1000 * int(row[j]) // peaks[j], 1000) for j in range(2))
            rows.append((x, y, int(item in hidden), Q(1, len(table.items))))
    total = sum(r[3] for r in rows)

    def cov(i, j):
        first = sum(r[3] * r[i] for r in rows) / total
        second = sum(r[3] * r[j] for r in rows) / total
        return sum(r[3] * (r[i] - first) * (r[j] - second) for r in rows) / total

    b, u, v = cov(0, 1), cov(0, 2), cov(1, 2)
    for rate in (Q(1, 10000), Q(1, 1000), Q(1, 100)):
        a, c = cov(0, 0) + rate, cov(1, 1) + rate
        det = a * c - b * b
        yield (round(10**6 * (c*u - b*v) / det),
               round(10**6 * (a*v - b*u) / det)) + (0,) * 10


class BaselineTests(TestCase):
    def test_question_weights_and_unreachable_positives(self):
        cases = [example([(0, 0), (1, 2)], [1]), example([]),
                 example([(3, 0), (1, 1), (0, 6), (1, 5), (2, 4)], [1, 3]),
                 example([(0, 0)], [0])]
        expected = tuple(two_columns(cases))
        self.assertEqual(fit(iter(cases)), expected)
        self.assertEqual(fit((t, h | {99999}) for t, h in reversed(cases)), expected)
        self.assertEqual(fit(iter(cases + cases)), expected)

    def test_empty_and_constant(self):
        empty = example([])
        zero = ((0,) * 12,) * 3
        for rows in ([], [empty], [example([(3,)] * 7, [2, 4])],
                     [example([(0,), (1,)])], [example([(0,), (1,)], [0, 1])]):
            self.assertEqual(fit(iter(rows)), zero)
        scores = raw_scores(empty[0], zero)
        self.assertEqual(len(scores), 15)
        self.assertTrue(all(x.shape == (0,) and x.dtype == np.int64 for x in scores))

    def test_exact_half_even(self):
        # At penalty .01 the slope is (25/26) times the difference in rates.
        rows = [(0,)] * 64 + [(1,)] * 64
        for n, rounded in [(13, 195312), (39, 585938)]:
            for start, sign in [(64, 1), (0, -1)]:
                slopes = fit([example(rows, range(start, start + n))])
                self.assertEqual(slopes[2][0], sign * rounded)
                self.assertTrue(all(type(x) is int for row in slopes for x in row))

    def test_collinear_and_large_common_denominator(self):
        primes = (53, 59, 61, 67, 71, 73, 79, 83, 89, 97, 101, 103)
        rows = (example([(0, 0)] * n + [(1, 1)] * n, range(n, 2*n)) for n in primes)
        expected = tuple((round(Q(10**6 * d, 2*d + 4)),) * 2 + (0,) * 10
                         for d in (10000, 1000, 100))
        self.assertEqual(fit(rows), expected)

    def test_twelve_distinct_slopes(self):
        # Centering leaves one varying coordinate per pair of candidates.
        rows, positive = [], []
        for j in range(12):
            for _ in range(j + 1):
                positive.append(len(rows) + (1 - j % 2))
                for value in (0, 2):
                    rows.append([1] * 12)
                    rows[-1][j] = value
        fitted = fit([example(rows, positive)])
        for row, d in zip(fitted, (10000, 1000, 100), strict=True):
            expected = tuple((-1)**j * round(Q(10**6 * (j+1) * d, (j+1) * d + 2 * len(rows)))
                             for j in range(12))
            self.assertEqual(row, expected)

    def test_raw_and_fitted_scores(self):
        table, _ = example([(i,) * 12 for i in (30000, 29997, 29999, 0, 0, 0, 0)])
        original = table.raw.copy()
        slopes = ((10**6,) * 12, (-10**6,) * 12, (0,) * 12)
        scores = raw_scores(table, slopes)
        self.assertIsInstance(scores, tuple)
        self.assertEqual(len(scores), 15)
        self.assertTrue(all(x.shape == (7,) and x.dtype == np.int64 for x in scores))
        for j in range(12):
            np.testing.assert_array_equal(scores[j], original[:, j])
        self.assertEqual(scores[12].tolist(), [12000000000, 11988000000, 11988000000, 0, 0, 0, 0])
        np.testing.assert_array_equal(scores[13], -scores[12])
        self.assertEqual(take(scores[0]), (0, 2, 1, 3, 4))
        self.assertEqual(take(scores[12]), (0, 1, 2, 3, 4))
        self.assertEqual(take(scores[14]), (0, 1, 2, 3, 4))
        np.testing.assert_array_equal(table.raw, original)
        with self.assertRaises(ValueError):
            raw_scores(table, ((2**60,) * 12,) * 3)

    def test_total_hits_and_order(self):
        self.assertEqual(select([0] * 15), 0)
        self.assertEqual(select([0] * 11 + [9, 9, 2, 9]), 11)
        self.assertEqual(select([3] * 12 + [7, 8, 8]), 13)
        self.assertEqual(select(np.arange(15, dtype=np.int64)), 14)
        for bad in ([1] * 14, [0] * 16, [2] * 14 + [1.5], [-1] * 15):
            with self.assertRaises(ValueError):
                select(bad)
