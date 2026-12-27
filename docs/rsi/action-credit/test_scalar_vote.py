"""Synthetic scalar checks, including a constructed cancellation counterexample."""
import json
from math import inf, nextafter
import unittest

import bank
from bank import ac
import scalar_vote as sv


def offer(key, a=(0, 0), b=(0, 0)):
    return ac.r.Offer(key, f"s-{key}", f"p-{key}",
                      tuple(f"{key}-{i}" for i in range(6)), a, b)


def formula(**kwargs):
    return json.dumps({**json.loads(ac.IDENTITY), **kwargs})


def cancellation():
    program = formula(trial_weight=["pos", "a0", 1, 1e-6],
                      trial_delta=["pos", "continuation", 1, -1])
    history = (ac.r.Feedback(offer("up", (1, 1)), "A", (10**10, 10**10)),
               ac.r.Feedback(offer("small"), "R", (0, 1)),
               ac.r.Feedback(offer("down", (1, 1)), "A", (-10**10, -10**10)))
    return program, offer("fresh", b=(1, 1)), history


class ScalarVote(unittest.TestCase):
    def check(self, program, case, expected, records=None, parent="original"):
        self.assertEqual(sv.vote(parent, ac.parse(program), case, records)[0], expected)
        submitted = ac.Update(parent, program, records)
        self.assertEqual(ac.votes(submitted, [case]), (expected,))

    def test_round_to_even_threshold(self):
        point = 5e-10
        above = nextafter(point, inf)
        for value in (0.0, nextafter(point, 0), point):
            self.check(formula(trial_delta=value), offer("x"), "R")
            self.check(formula(trial_delta=above, keep_delta=value), offer("x"), "W")
        self.check(formula(trial_delta=above, keep_delta=above), offer("x"), "A")

    def test_guarded_division_and_intermediate_saturation(self):
        for sign in (-1, 1):
            for d, expected in ((nextafter(1e-9, 0), "R"), (1e-9, "A")):
                trial = ["abs", ["div", 1, sign*d]]
                self.check(formula(trial_delta=trial, keep_delta=1), offer("x"), expected)
        limit = ["mul", 1000, 1000]
        delta = ["sub", ["mul", limit, 2], limit]
        self.check(formula(trial_delta=delta), offer("x"), "R")

    def test_tiny_weights_and_support(self):
        records = tuple(ac.r.Feedback(offer(key), "R", (0, 0)) for key in ("a", "b"))
        for weight, expected in ((0, "R"), (5e-324, "A"), (1e-200, "A"), (2, "A")):
            program = formula(trial_weight=weight, trial_delta=["sub", "ess", 1.5], keep_delta=1)
            self.check(program, offer("x"), expected, records)
        # The agreement boundary is strict. A zero in one half is insufficient.
        prior = (ac.r.Feedback(offer("old", (0, 1)), "A", (1, 1)),)
        program = formula(trial_weight="same_a", trial_delta=["sub", "n", 0.5])
        self.check(program, offer("x", (1, 0)), "A", prior)
        self.check(program, offer("x", (1, 1)), "R", prior)

    def test_cancellation_behind_strict_positive_branch(self):
        # The exact sum 100000 + 5e-12 - 100000 is positive. A left-to-right
        # addition loses the small term before the discontinuous branch.
        code, case, rows = cancellation()
        args = "original", ac.parse(code), case, rows
        self.assertEqual(sv.vote(*args)[0], "A")
        self.assertEqual(sv.vote(*args, accumulate=sv.sequential)[0], "R")
        # Adjacent opposite terms remove this dependence on summation order.
        self.check(code, case, "A", (rows[0], rows[2], rows[1]))

    def test_all_parents_fits_panels_and_missing_action(self):
        def batch(bank_id, groups):
            group = groups[0]
            actions = [(-1, 1), (1, -2), (1, 1)]
            if group == 50:
                actions.pop()
            rows = tuple(offer(f"{group}/{i}", (x, x), (y, y)) for i, (x, y) in enumerate(actions))
            return bank.Batch(rows, {row.key: (3, 3) for row in rows})

        values = sv.verify(batch, [ac.IDENTITY, ac.SIGNED])
        self.assertEqual(values["sampled_votes"], (3 + 2) * 3 * 3 * 2)
        self.assertEqual(values["positions"]["second/cautious"], {"R": 0, "W": 1, "A": None})
        self.assertEqual(values["scalar_vector_disagreements"], [])
        self.assertEqual(values["summation_disagreements"], [])
