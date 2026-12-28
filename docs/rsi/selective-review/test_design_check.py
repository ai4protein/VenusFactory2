"""Synthetic tests for the exact two-position design."""

from fractions import Fraction as F
from importlib.util import module_from_spec, spec_from_file_location
from itertools import product
from pathlib import Path
from random import Random
import unittest
from unittest.mock import patch


_spec = spec_from_file_location("_local_design_check", Path(__file__).with_name("design_check.py"))
audit = module_from_spec(_spec)
_spec.loader.exec_module(audit)

BALANCED = [1] * 8
EXTREME = [16, 1, 16, 1, 1, 1, 1, 1]


class DesignCheckTests(unittest.TestCase):
    def test_marginals_from_closed_form(self):
        for tickets in (BALANCED, [16] * 8, EXTREME, list(range(1, 9))):
            w = sum(tickets)
            z = (w*w - sum(t*t for t in tickets)) // 2
            # One quarter uniform pairs and three quarters product-weighted.
            expected = tuple(F(1, 16) + F(3*t*(w-t), 4*z) for t in tickets)
            self.assertEqual(audit.probabilities(tickets), expected)
            self.assertEqual(sum(expected), 2)
            self.assertTrue(all(p > F(1, 16) for p in expected))

    def test_every_binary_outcome(self):
        for y in product((0, 1), repeat=8):
            for tickets in (BALANCED, EXTREME):
                for old in ([0, 1], [1, 2], [3, 4]):
                    result = audit.verify(tickets, [1, 0], old, y)
                    truth = y[0] + y[1] - y[old[0]] - y[old[1]]
                    self.assertIs(type(result["truth"]), int)
                    self.assertEqual(result["truth"], truth)
                    self.assertIs(type(result["mean"]), F)
                    self.assertEqual(result["mean"], truth)
                    self.assertIs(type(result["variance"]), F)
                    self.assertGreaterEqual(result["variance"], 0)
                    if old == [0, 1]:
                        self.assertEqual(result["variance"], 0)

    def test_equal_tickets_variance_and_direction(self):
        # Constant labels give zero gain but a noisy estimate when sets differ.
        all_hits = [1] * 8
        self.assertEqual(audit.verify(BALANCED, [0, 1], [2, 3], all_hits)["variance"],
                         F(24, 7))
        self.assertEqual(audit.verify(BALANCED, [0, 1], [1, 2], all_hits)["variance"],
                         F(12, 7))
        labels = [1, 1, 0, 0, 0, 0, 0, 0]
        for tickets in (BALANCED, EXTREME):
            forward = audit.verify(tickets, [0, 1], [2, 3], labels)
            reverse = audit.verify(tickets, [2, 3], [0, 1], labels)
            self.assertEqual((forward["mean"], reverse["mean"]), (2, -2))
            self.assertEqual(forward["variance"], reverse["variance"])
        self.assertEqual(audit.verify(BALANCED, [0, 1], [2, 3], labels)["variance"],
                         F(12, 7))

    def test_integer_sampling_boundaries(self):
        pairs = [(i, j) for i in range(7) for j in range(i+1, 8)]
        z = sum(EXTREME[i] * EXTREME[j] for i, j in pairs)
        offset = 0
        with patch.object(audit, "Random") as rng:
            draw = rng.return_value.randrange
            for pair in pairs:
                i, j = pair
                end = offset + z + 84 * EXTREME[i] * EXTREME[j]
                for ticket in (offset, end-1):
                    draw.return_value = ticket
                    self.assertEqual(audit.sample(EXTREME, 123), pair)
                    rng.assert_called_with(123)
                    draw.assert_called_with(112*z)
                offset = end
            self.assertEqual(draw.call_count, 56)
            self.assertEqual(offset, 112*z)
        for seed in range(50):
            index = Random(seed).randrange(28 * 112) // 112
            self.assertEqual(audit.sample(BALANCED, seed), pairs[index])

    def test_reject_bad_inputs(self):
        for malformed in ([1] * 7, [1] * 7 + [0], [1] * 7 + [17]):
            with self.assertRaises(ValueError):
                audit.probabilities(malformed)
        with self.assertRaises(ValueError):
            audit.verify(BALANCED, [1, 1], [2, 3], [0] * 8)
        with self.assertRaises(ValueError):
            audit.verify(BALANCED, [1, 4], [2, 3], [0] * 7 + [2])


if __name__ == "__main__":
    unittest.main()
