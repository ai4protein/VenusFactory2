"""Synthetic checks of paired reviewer upgrade evidence."""

from dataclasses import FrozenInstanceError
from decimal import Decimal, ROUND_HALF_EVEN, localcontext
from itertools import product
import unittest

from agent.scientist.evidence_lab.review_signal import Profile, signal


BASE = Profile((600, 700, 800, 900), (0, 0, 1, 2, 2))
OFFER = Profile((500, 600, 900, 800), (1, 1, 2, 2, 2))
OLDER = Profile((600, 700, 800, 500), (0, 0, 1, 2, 0))


class ReviewSignalTests(unittest.TestCase):
    def test_order_sign_and_units(self):
        got = signal(BASE, OFFER, OLDER, 1000)
        self.assertEqual(got, (50_000, 100_000, 50_000, 100_000, 750_000,
                               250_000, 600_000, 200_000, 400_000, -200_000))
        self.assertTrue(all(type(v) is int for v in got))
        swapped = signal(BASE, OLDER, OFFER, 1000)
        self.assertEqual(swapped[::2], got[1::2])
        self.assertEqual(swapped[1::2], got[::2])
        reverse = signal(OFFER, BASE, None, 1000)
        self.assertEqual(reverse[::2], (-50_000, 50_000, 250_000, 600_000, -400_000))

    def test_missing_previous_ties_and_action_changes(self):
        self.assertEqual(signal(BASE, BASE, BASE, 1000), (0,) * 10)
        got = signal(BASE, OFFER, None, 1000)
        self.assertEqual(got[1::2], (0,) * 5)
        self.assertEqual(got[::2], signal(BASE, OFFER, OLDER, 1000)[::2])
        switches = Profile((0, 0, 0, 0), (1, 2))
        other = Profile(switches.folds, (2, 1))
        self.assertEqual(signal(switches, other, None, 1)[::2], (0, 0, 0, 1_000_000, 0))

    def test_exact_endpoints(self):
        high = Profile((1,) * 4, (0,))
        low = Profile((0,) * 4, (2,))
        self.assertEqual(signal(high, low, None, 1)[::2],
                         (1_000_000, 0, 1_000_000, 1_000_000, 1_000_000))
        self.assertEqual(signal(low, high, None, 1)[::2],
                         (-1_000_000, 0, 0, 1_000_000, -1_000_000))
        a = Profile((0, 1, 0, 1), (0,))
        b = Profile((1, 0, 1, 0), (0,))
        self.assertEqual(signal(a, b, None, 1)[::2], (0, 577_350, 500_000, 0, 0))

    def test_half_even_for_mean_and_square_root_without_floats(self):
        # With a single nonzero reduction the SE equals the absolute mean.
        # A one-unit perturbation is invisible to a floating point comparison.
        tick = 10**400
        unit = 500_000 * tick
        blank = Profile((0,) * 4, (1,))
        for odd, tied in ((1, 0), (3, 2), (5, 2), (7, 4)):
            for shift, expected in ((-1, odd // 2), (0, tied), (1, odd // 2 + 1)):
                point = Profile((odd * tick + shift, 0, 0, 0), (1,))
                plus = signal(point, blank, None, unit)
                minus = signal(blank, point, None, unit)
                self.assertEqual(plus[::2], (expected, expected, 250_000, 0, 0))
                self.assertEqual(minus[::2], (-expected, expected, 0, 0, 0))

    def test_half_even_for_action_rates(self):
        base = Profile((0,) * 4, (0,) * 128)
        for count, answer in ((1, 7812), (3, 23438)):
            other = Profile(base.folds, (2,) * count + (0,) * (128 - count))
            self.assertEqual(signal(base, other, None, 1)[::2][-2:], (answer, answer))
            self.assertEqual(signal(other, base, None, 1)[::2][-2:], (answer, -answer))

    def test_centered_decimal_reference_over_all_small_paired_differences(self):
        base = Profile((2,) * 4, (0,))
        with localcontext() as context:
            context.prec = 80
            for diff in product(range(-2, 3), repeat=4):
                other = Profile(tuple(2 - x for x in diff), base.actions)
                gains = [Decimal(v) / 4 for v in diff]
                mean = sum(gains) / 4
                sd = (sum((g - mean) ** 2 for g in gains) / 3).sqrt()
                reference = [mean, sd / 2, Decimal(sum(g > 0 for g in gains)) / 4]
                expected = tuple(int((v * 1_000_000).to_integral_value(rounding=ROUND_HALF_EVEN))
                                 for v in reference)
                self.assertEqual(signal(base, other, None, 4)[::2][:3], expected)

    def test_profile_integrity(self):
        for bad in (None, [], [0] * 4, (0,) * 3, (0,) * 5, (False,) * 4,
                    (0, 1, 2, -1), (1.0,) * 4, ("1",) * 4):
            with self.assertRaises(ValueError):
                Profile(bad, (0,))
        for bad in (None, [], [0], (), (-1,), (3,), (True,), (1.0,), (0, "2")):
            with self.assertRaises(ValueError):
                Profile((0,) * 4, bad)
        with self.assertRaises(FrozenInstanceError):
            BASE.actions = (0,)
        with self.assertRaises(FrozenInstanceError):
            BASE.folds = (0,) * 4

    def test_invalid_comparisons(self):
        for unit in (False, True, 0, -1, 1000.0, None, "1000"):
            with self.assertRaises(ValueError):
                signal(BASE, OFFER, OLDER, unit)
        long = Profile((0,) * 4, (1,) * 6)
        high = Profile((0, 0, 1001, 0), BASE.actions)
        for bad in (False, 1, {}, (BASE.folds, BASE.actions), high, long):
            for index in range(3):
                args = [BASE, OFFER, OLDER]
                args[index] = bad
                with self.assertRaises(ValueError):
                    signal(*args, unit=1000)
        for args in ((None, BASE, OLDER), (BASE, None, None), (BASE, long, None)):
            with self.assertRaises(ValueError):
                signal(*args, unit=1000)


if __name__ == "__main__":
    unittest.main()
