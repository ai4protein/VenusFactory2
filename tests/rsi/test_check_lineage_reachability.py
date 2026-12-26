"""Synthetic gates checked by exact arithmetic and nested parameter boxes."""
from fractions import Fraction
from itertools import product
from random import Random
from unittest import TestCase

from scripts.evidence_lab.check_lineage_reachability import distances


def by_radius(gate, a, b):
    """Independent oracle: search expanding boxes, using corner extrema."""
    def moments(batch):
        mean = Fraction(sum(batch), len(batch))
        return mean, sum(abs(t-mean) for t in batch)/len(batch)

    x, sx = moments(a)
    y, sy = moments(b)
    result = dict.fromkeys("RAW")
    for radius in range(201):
        limits = [(max(lo, center-radius), min(100, center+radius))
                  for center, lo in zip(gate, (-100, 0, -100), strict=True)]
        # The trial score is linear in u. The review score is affine in
        # each of w and v with the other one fixed, so its extrema occur
        # at corners. All such corners have integer coordinates.
        for u, w, v in product(*limits):
            if x <= Fraction(u, 100)*sx:
                action = "R"
            else:
                cutoff = Fraction(v, 100)*(w*sx + (100-w)*sy)
                action = "A" if w*x+(100-w)*y > cutoff else "W"
            if result[action] is None:
                result[action] = radius
        if None not in result.values():
            break
    return result


class ReachabilityTest(TestCase):
    def test_constant_batches(self):
        gate = [0, 50, 0]
        self.assertEqual(distances(gate, [0]*16, [1]*16), dict(R=0, A=None, W=None))
        self.assertEqual(distances(gate, [-1]*16, [1]*16), dict(R=0, A=None, W=None))
        self.assertEqual(distances(gate, [3]*16, [1]*16), dict(R=None, A=0, W=None))
        self.assertEqual(distances(gate, [1]*16, [-1]*16), dict(R=None, A=1, W=0))
        self.assertEqual(distances([0, 100, 0], [1]*16, [0]*16), dict(R=None, A=0, W=100))

    def test_strict_thresholds_and_boundary_200(self):
        half = [-1, 3]*8
        self.assertEqual(distances([50, 50, 50], half, half), dict(R=0, A=1, W=1))
        self.assertEqual(distances([100, 50, -100], half, half), dict(R=0, A=51, W=150))
        positive = [0, 2]*8
        self.assertEqual(distances([-100, 50, -100], positive, positive),
                         dict(R=200, A=0, W=200))
        self.assertEqual(distances([-100, 50, 0], [-2, 0]*8, positive),
                         dict(R=0, A=None, W=None))

    def test_joint_changes_to_three_coordinates(self):
        a, b = [-1, 3]*8, [-3, 1]*8
        # Admission iff u < 50. Continuation iff w-v > 50.
        # With radius 25 the best (w,v)=(45,-5) is exactly on the boundary.
        self.assertEqual(distances([60, 20, 20], a, b), dict(R=0, A=26, W=11))
        self.assertEqual(distances([0, 80, -20], a, b), dict(R=50, A=0, W=25))

    def test_exact_with_large_offsets_and_fractional_mad(self):
        n = 10**24
        self.assertEqual(distances([0, 50, 0], [n]*16, [-n]*15+[1-n]),
                         dict(R=None, A=0, W=1))
        rng = Random(383)
        for _ in range(24):
            a = [rng.randint(-50, 35) for _ in range(16)]
            b = [rng.randint(-25, 55) for _ in range(16)]
            gate = [rng.randint(-100, 100), rng.randint(0, 100), rng.randint(-100, 100)]
            self.assertEqual(distances(gate, a, b), by_radius(gate, a, b))

    def test_invalid_parameters_and_batches(self):
        for gate in ([0, -1, 0], [0, 101, 0], [0, 1], [-101, 0, 0], [1, 1, True]):
            with self.assertRaises(ValueError):
                distances(gate, [0]*16, [0]*16)
        for batch in ([0]*15, [0]*17, [True]*16, [1.0]*16):
            with self.assertRaises(ValueError):
                distances([0, 0, 0], [0]*16, batch)
