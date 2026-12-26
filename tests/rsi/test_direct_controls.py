"""Synthetic tests only. Exhaustive decisions do not use fitted gain tables."""
from collections import Counter
from itertools import product
import json
import unittest

from scripts.evidence_lab import direct_controls as controls


def loss(sample, decide):
    total = 0
    for (h, x, y, z), n in sample.items():
        b, c = decide(h, x, y)
        if c and not b:
            raise AssertionError("an untried alternative cannot be continued")
        total += n * ((max(-y, 0) if b else max(y, 0))
                      + (max(-z, 0) if c else max(z, 0)))
    return total


def exhaustive(sample, with_prior):
    def gate_key(h, x):
        return (h if with_prior else None, x)

    gates = sorted({gate_key(h, x) for h, x, _, _ in sample})
    reviews = sorted({(gate_key(h, x), y) for h, x, y, _ in sample})
    best = None
    for decisions in product((False, True), repeat=len(gates)+len(reviews)):
        trials = dict(zip(gates, decisions))
        stays = dict(zip(reviews, decisions[len(gates):]))

        def decide(h, x, y):
            key = gate_key(h, x)
            return trials[key], trials[key] and stays[key, y]

        cost = loss(sample, decide)
        if best is None or cost < best:
            best = cost
    return best


class DirectControlTests(unittest.TestCase):
    def test_fixed_controls(self):
        self.assertEqual(set(controls.NAMES), {"strict", "nonstrict", "all", "none",
                                              "prior4", "prior_only", "calibrated", "empirical"})
        for name, h, x, y, expected in (
            ("strict", 9, 0, 5, (False, False)),
            ("strict", 9, 1, -1, (True, False)),
            ("nonstrict", -7, 0, 0, (True, True)),
            ("nonstrict", 7, -1, 8, (False, False)),
            ("all", 0, -1, -5, (True, True)),
            ("none", 1, 8, 1, (False, False)),
            ("prior4", 2, -8, 9, (False, False)),
            ("prior4", 2, -7, -1, (True, False)),
            ("prior4", -2, 9, 0, (True, True)),
            ("prior_only", 0, 7, 1, (False, False)),
            ("prior_only", 1, -8, -9, (True, True)),
        ):
            with self.subTest(name=name, h=h, x=x, y=y):
                self.assertEqual(controls.act({}, name, h, x, y), expected)
        with self.assertRaises(ValueError):
            controls.act({}, "unregistered", 1, 2, 3)

    def test_grid_really_has_two_weights_and_preserves_tie_order(self):
        # First comparison needs px>0 and pr>5. Second needs px<2.
        sample = Counter({(1, 0, -5, 10): 1, (-1, 2, 10, 3): 1})
        fitted = controls.fit(sample)
        self.assertEqual((fitted["px"], fitted["pr"]), (1, 8))
        self.assertEqual(loss(sample, lambda *v: controls.act(fitted, "calibrated", *v)), 5)
        tied = controls.fit(Counter({(0, 1, 2, 3): 2}))
        self.assertEqual((tied["px"], tied["pr"]), (4, 4))
        # px can be either 0 or 1. The first one after 4 wins.
        tied = controls.fit(Counter({(-1, 2, 10, 3): 2}))
        self.assertEqual((tied["px"], tied["pr"]), (0, 4))

    def test_empirical_multiplicity_coupling_and_unseen_fallback(self):
        sample = Counter({(9, 1, 2, 3): 2, (-3, 1, 2, -5): 1, (4, 1, -1, -4): 1,
                          (0, -3, -5, 8): 1, (1, 3, 0, 0): 1, (1, 2, 2, 0): 1})
        fitted = json.loads(json.dumps(controls.fit(sample)))
        self.assertEqual(fitted, controls.fit(sample))

        def lookup(x, y):
            return controls.act(fitted, "empirical", -10000, x, y)

        self.assertEqual(lookup(1, 2), (True, True))
        self.assertEqual(lookup(1, -1), (True, False))
        self.assertEqual(lookup(-3, -5), (True, True))
        self.assertEqual(lookup(3, 0), (False, False))
        self.assertEqual(lookup(2, 2), (True, False))
        self.assertEqual(lookup(0, 0), (True, True))
        self.assertEqual(lookup(-1, 9), (False, False))
        self.assertEqual(lookup(-3, 3), (True, True))
        self.assertEqual(lookup(-3, 2), (True, False))
        self.assertEqual(lookup(3, 5), (False, False))
        self.assertEqual(loss(sample, lambda h, x, y: lookup(x, y)), 11)

    def test_prior_and_nonprior_lower_bounds_by_hand_and_exhaustion(self):
        sample = Counter({(1, 0, 3, 5): 2, (-1, 0, 3, -8): 2,
                          (1, 0, -4, -6): 1, (-1, 0, -4, 7): 1})
        # Refusal costs 29. Split by prior, trial gains are 12+9.
        # Without h, only y=-4 has a positive last-period gain (1).
        self.assertEqual(controls.lower_bound(sample), 8)
        self.assertEqual(controls.lower_bound(sample, with_prior=False), 24)
        sample.update({(1, 1, -5, 8): 2, (2, -4, -3, 2): 1})
        for prior, expected in ((True, 20), (False, 36)):
            observed = controls.lower_bound(sample, with_prior=prior)
            self.assertIs(type(observed), int)
            self.assertEqual(observed, expected)
            self.assertEqual(observed, exhaustive(sample, prior))
        fitted = controls.fit(sample)
        self.assertEqual(loss(sample, lambda *v: controls.act(fitted, "empirical", *v)), 36)

    def test_gate_is_independent_of_y_for_every_method(self):
        fitted = controls.fit(Counter({(1, -1, 2, 3): 2, (1, 0, 0, 0): 1}))
        for name in controls.NAMES:
            for h, x in product((-1, 0, 1), repeat=2):
                gates = set()
                for y in (-10000, -1, 0, 1, 2, 10000):
                    b, c = controls.act(fitted, name, h, x, y)
                    self.assertIs(type(b), bool)
                    self.assertIs(type(c), bool)
                    self.assertFalse(c and not b)
                    gates.add(b)
                self.assertEqual(len(gates), 1)

    def test_empty_zero_and_invalid_counts(self):
        empty = Counter({(1, 1, 1, 2): 0})
        self.assertEqual(controls.lower_bound(empty), 0)
        self.assertEqual(controls.fit(empty), controls.fit(Counter()))
        for sample in (Counter({(1, 2, 3, 4): -1}), Counter({(0, 1, 2, 3): 0.5}),
                       Counter({(1, 2, 3): 1}), Counter({(-10001, 1, 2, 3): 1}),
                       Counter({(0, 1, True, 3): 1})):
            for fn in (controls.fit, controls.lower_bound):
                with self.assertRaises(ValueError):
                    fn(sample)


if __name__ == "__main__":
    unittest.main()
