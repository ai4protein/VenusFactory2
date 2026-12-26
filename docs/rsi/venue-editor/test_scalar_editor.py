"""Synthetic equivalence tests for the independent scalar editor."""
from copy import deepcopy
from random import Random
import unittest

import numpy as np

from agent.scientist.evidence_lab import salience
import scalar_editor as scalar


BASE = dict(edit=1, trial="a", keep=["add", "a", "b"])


def sample(gains):
    # With a unit edit, the first stratum's linear term equals the period gain.
    row = np.zeros((8, 3, 2), dtype=np.int64)
    row[:2, 0, 1] = 1
    row[2:, 0, 0] = gains
    return row


class ScalarEditor(unittest.TestCase):
    def compare(self, spec, rows):
        ds, gs, actions, utilities = salience.apply(spec, rows)
        admitted = salience.admit(spec, gs[:, :2])
        continued = salience.retain(spec, gs[:, :2], gs[:, 2:4])
        for i, row in enumerate(rows):
            expected = ds[i].tolist(), gs[i].tolist(), int(actions[i]), int(utilities[i])
            result = scalar.evaluate(spec, row.tolist())
            self.assertEqual(result, expected)
            self.assertTrue(all(type(x) is int for x in (*result[0], *result[1], *result[2:])))
            a, b = gs[i, :2], gs[i, 2:4]
            self.assertIs(scalar.admit(spec, a), bool(admitted[i]))
            self.assertIs(scalar.retain(spec, a, b), bool(continued[i]))
            self.assertEqual(scalar.decide(spec, a, b), int(actions[i]))

    def test_entry_review_and_return_boundaries(self):
        cases = [
            ([-9, 9, 5, 8, 42, 13], 0, 0),       # entry tie
            ([1, 0, -2, 1, 1000, 0], 1, -1),     # review tie
            ([1, 0, -2, 2, -7, 3], 2, -4),       # keeps a harmful proposal
            ([3, 5, 2, 9, 1, 3], 2, 15),
        ]
        for gains, action, utility in cases:
            self.assertEqual(scalar.evaluate(BASE, sample(gains)),
                             ([10000, 0, 0], gains, action, utility))
        self.compare(BASE, np.stack([sample(g) for g, _, _ in cases]))
        self.assertFalse(scalar.admit(BASE, [-9, 9]))
        self.assertTrue(scalar.retain(BASE, [-9, 9], [5, 8]))
        for terminal in (-10**9, 10**9):
            for trial in (-99, 99):
                row = sample([-1, 0, trial, trial, terminal, terminal])
                self.assertEqual(scalar.evaluate(BASE, row)[2:], (0, 0))
            self.assertEqual(scalar.evaluate(BASE, sample([1, 0, -3, 0, terminal, 0]))[2:], (1, -3))

    def test_two_distinct_rounding_conventions(self):
        row = sample([1, -1, 1, -1, 1, -1])
        row[:2, :, 1] = 1
        row[4:, 1, 0] = [1, -1, 1, -1]
        row[6:, 2, 0] = [1, -1]
        # With half edits the three strata together give +/- 0.5, 1, 1.5.
        self.assertEqual(scalar.evaluate(dict(BASE, edit=.5), row)[1], [1, -1, 1, -1, 2, -2])
        for coeff, amount in ((.00025, 2), (-.00025, -2), (.00035, 4),
                              (-.00035, -4), (2, 10000), (-2, -10000)):
            spec = dict(BASE, edit=coeff)
            self.assertEqual(scalar.evaluate(spec, row)[0], [amount]*3)
            self.compare(spec, row[None])

    def test_support_limits_and_intermediate_clipping(self):
        row = np.full((8, 3, 2), 10**9, dtype=np.int64)
        row[2:, :, 0] *= -1
        always = dict(BASE, trial=1, keep=1)
        self.assertEqual(scalar.evaluate(always, row),
                         ([10000]*3, [-6*10**9]*6, 2, -24*10**9))
        self.compare(always, row[None])
        row[:2, 1, 1] = 0
        for denominator, answer in [(0, 0), (9.99e-10, 0), (1e-9, 10000), (-1e-9, -10000)]:
            spec = dict(BASE, edit=["div", 1, denominator])
            self.assertEqual(scalar.evaluate(spec, row)[0], [answer, 0, answer])
            self.compare(spec, row[None])
        clipped = ["sub", ["mul", 1000, ["mul", 1000, 1000]], ["mul", 1000, 1000]]
        self.assertEqual(scalar.evaluate(dict(BASE, edit=clipped), row)[0], [0, 0, 0])
        self.assertEqual(scalar.decide(BASE, [10**10]*2, [-10**10]*2), 1)

    def test_scalar_matches_vectorized_diverse_expressions(self):
        rng = np.random.default_rng(709)
        rows = rng.integers(-10**9, 10**9+1, size=(24, 8, 3, 2), dtype=np.int64)
        rows[..., 1] = abs(rows[..., 1])
        rows[0] = 0
        rows[1, :2, 0, 1] = 0
        rows[2, 0] = 0
        rows[3, 1] = 0
        specs = [
            salience.DEFAULT,
            dict(edit=["pos", "k", ["min", "d", "m"], ["max", "u", "v"]],
                 trial=["sub", "a", "s"], keep=["add", "b", "t"]),
            dict(edit=["mul", ["div", "n", "N"], ["neg", ["abs", "m"]]],
                 trial=["pos", "s", "a", 1], keep=["sub", ["abs", "b"], "t"]),
        ]
        rand = Random(821)

        def tree(variables, depth):
            if not depth or rand.random() < .25:
                return rand.choice([*variables, 0, 1, -.5, -1000, 1e-9])
            op = rand.choice(("add", "sub", "mul", "div", "min", "max", "neg", "abs", "pos"))
            n = {"neg": 1, "abs": 1, "pos": 3}.get(op, 2)
            return [op] + [tree(variables, depth-1) for _ in range(n)]

        for _ in range(40):
            specs.append(dict(edit=tree("dmnNuvk", 3), trial=tree("as", 3), keep=tree("asbt", 3)))
        before = rows.copy()
        for spec in specs:
            original = deepcopy(spec)
            self.compare(spec, rows)
            self.assertEqual(spec, original)
        np.testing.assert_array_equal(rows, before)

    def test_schema_depth_and_size(self):
        def expression(n):
            return 1 if n == 1 else ["add", expression(n//2), expression(n-n//2)]

        nested = "a"
        for _ in range(9):
            nested = ["neg", nested]
        permitted = dict(BASE, trial=nested, edit=expression(24))
        self.compare(permitted, sample([0]*6)[None])
        invalid = [
            dict(BASE, trial=["neg", nested]), dict(BASE, edit=expression(25)),
            dict(BASE, trial="b"), dict(BASE, keep="c"), dict(BASE, edit="a"),
            dict(BASE, keep=["sub", 1]), dict(BASE, edit=["call", "k"]),
            dict(BASE, trial=["pos", 1, 2, False]), dict(BASE, edit=float("nan")),
            dict(BASE, keep=float("inf")), dict(BASE, extra=0), dict(BASE, trial=1001),
        ]
        for spec in invalid:
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                scalar.evaluate(spec, sample([0]*6))
            with self.assertRaises(ValueError):
                salience.validate(spec)

    def test_invalid_observations(self):
        row = sample([0]*6)
        for bad in (row[:-1], row[:, :2], row.astype(float), row.astype(np.int32),
                    row.tolist()+[[]], -row, row+10**9):
            with self.assertRaises(ValueError):
                scalar.evaluate(BASE, bad)
        for pair in ([0], [True, 1], [0, 1.5], [-10**10-1, 0], [0, 10**10+1]):
            with self.assertRaises(ValueError):
                scalar.admit(BASE, pair)
            with self.assertRaises(ValueError):
                scalar.decide(BASE, [0, 0], pair)


if __name__ == "__main__":
    unittest.main()
