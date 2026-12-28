"""Synthetic reference fits checked against rational normal equations."""

from fractions import Fraction as F
from math import isclose
import unittest

from check_ridge import reference


def _exact(samples):
    # Tiny test fixtures only. Eliminate the penalized system exactly.
    a = [[F(0) for _ in range(9)] for _ in range(8)]
    for i in range(8):
        a[i][i] = F(1, 2) if i == 0 else F(2)
    for x, y, w in samples:
        for i in range(8):
            for j, value in enumerate((*x, y)):
                a[i][j] += F(w) * F(x[i]) * F(value)
    for i in range(8):
        pivot = a[i][i]
        a[i] = [v / pivot for v in a[i]]
        for j in range(8):
            if j != i:
                a[j] = [v - a[j][i] * p for v, p in zip(a[j], a[i])]
    return [float(row[8]) for row in a]


class RidgeTest(unittest.TestCase):
    def compare(self, samples, tolerance=2e-12):
        target = _exact(samples)
        for data in (samples, samples[::-1]):
            actual = reference(data)
            self.assertEqual(len(actual), 8)
            for b, truth in zip(actual, target):
                self.assertIs(type(b), float)
                self.assertTrue(isclose(b, truth, rel_tol=tolerance, abs_tol=tolerance),
                                (b, truth))

    def test_empty_and_intercept(self):
        self.assertEqual(reference([]), [0.0] * 8)
        x = [1] + [0] * 7
        b = reference([(x, 4, 0.5), (x, -1, 1)])
        self.assertAlmostEqual(b[0], 0.5)
        self.assertEqual(b[1:], [0.0] * 7)

    def test_single_row_and_duplicate_columns(self):
        self.compare([((1, 1, 0, 0, 0, 0, 0, 0), 3, 1)])
        self.compare([([1, n, n, -n, 0, 1, 1, 1], 2 - n, 0.5) for n in range(-5, 6)])

    def test_heterogeneous_weights(self):
        samples = [([1] + [((n * j + j ** 2) % 11 - 5) / 4 for j in range(1, 8)],
                    (n % 5 - 2) / 8, (0.5, 1.0, 0.125, 2.0)[n % 4])
                   for n in range(17)]
        self.compare(samples)

    def test_ill_conditioned_nearly_parallel_columns(self):
        # The weighted design spans very different scales. Its Gram matrix
        # can lose the slope penalty on the two largest features.
        samples = [((1, 10**8 + n, 10**8 - n, n, -n, n / 2**20, n % 2, 0),
                    n % 3 - 1, 0.5 if n % 2 else 1) for n in range(-6, 7)]
        self.compare(samples, 2e-7)

    def test_invalid_input(self):
        x = [1] + [0] * 7
        invalid = [None, (), [None], [(x, 1)], [(x[:-1], 0, 1)], [(x + [0], 0, 1)],
                   [([0] * 8, 1, 1)], [(x, 0, 0)], [(x, 0, -1)]]
        for bad in (True, None, "1", complex(1), float("inf"), float("nan")):
            invalid.extend([[(x, bad, 1)], [(x, 1, bad)], [(x[:-1] + [bad], 1, 1)]])
        for data in invalid:
            with self.assertRaises(ValueError):
                reference(data)


if __name__ == "__main__":
    unittest.main()
