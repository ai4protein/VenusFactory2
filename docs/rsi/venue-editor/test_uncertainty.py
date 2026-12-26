"""Synthetic, independent checks for uncertainty.py. No study data."""
import json
import math
from statistics import fmean, stdev
import unittest
from unittest.mock import patch

import numpy as np

import uncertainty as u


def quantile(sample, level):
    ordered = sorted(sample)
    x = (len(ordered)-1)*level
    i = int(x)
    return ordered[i] + (x-i)*(ordered[math.ceil(x)]-ordered[i])


def direct(data, seed, draws, level):
    """Slow reference indexing the full Cartesian product on every draw."""
    row, col = [np.random.Generator(np.random.PCG64(s))
                for s in np.random.SeedSequence(seed).spawn(2)]
    n, m = next(iter(data.values())).shape
    sample = {name: [] for name in data}
    for _ in range(draws):
        ii = row.integers(n, size=n, dtype=np.int64)
        jj = col.integers(m, size=m, dtype=np.int64)
        for name, matrix in data.items():
            sample[name].append(fmean(matrix[i, j] for i in ii for j in jj))
    point = {name: fmean(x.flat) for name, x in data.items()}
    se = {name: stdev(values) for name, values in sample.items()}
    z = {name: [abs(v-point[name])/se[name] for v in values]
         for name, values in sample.items() if se[name] > 0}
    common = quantile([max(draw) for draw in zip(*z.values())], level)
    return point, se, {name: quantile(values, level) for name, values in z.items()}, common


class Crossed(unittest.TestCase):
    def setUp(self):
        self.data = {
            "first": np.array([[0., 1., 4., 1.], [-5., 1., 0., 4.], [2., -1., 3., 0.]]),
            "second": np.array([[1, 8, 0, 2], [7, 3, 2, -3], [-4, 3, -9, 7]]),
            "paths": np.repeat([[2], [-1], [3]], 4, axis=1),
            "journals": np.tile([3, -2, 1, 8], (3, 1)),
        }

    def test_matches_cartesian_oracle_and_delete_one(self):
        args = (482, 541, .913)
        point, se, marginal, common = direct(self.data, *args)
        actual = u.summarize(self.data, *args)
        self.assertAlmostEqual(actual["critical"], common, places=12)
        self.assertEqual((actual["paths"], actual["journals"]), (3, 4))
        self.assertEqual(actual["inferable_count"], 4)
        self.assertEqual(list(actual["contrasts"]), list(self.data))
        self.assertEqual(json.loads(json.dumps(actual, allow_nan=False)), actual)
        for name, x in self.data.items():
            observed = actual["contrasts"][name]
            self.assertTrue(observed["inferable"])
            self.assertAlmostEqual(observed["mean"], point[name], places=12)
            self.assertAlmostEqual(observed["se"], se[name], places=12)
            for kind, cutoff in [("marginal", marginal[name]), ("adjusted", common)]:
                expected = [point[name] + sign*cutoff*se[name] for sign in (-1, 1)]
                np.testing.assert_allclose(observed[kind], expected, rtol=0, atol=1e-12)
            for axis, field in enumerate(("leave_one_path", "leave_one_journal")):
                deleted = [np.delete(x, i, axis=axis).mean() for i in range(x.shape[axis])]
                np.testing.assert_allclose(observed[field], [min(deleted), max(deleted)],
                                           rtol=0, atol=1e-12)
            self.assertLessEqual(observed["adjusted"][0], observed["marginal"][0])
            self.assertGreaterEqual(observed["adjusted"][1], observed["marginal"][1])
        first = actual["contrasts"]["first"]
        self.assertEqual([first[k] for k in ("positive", "zero", "negative")], [7, 3, 2])

    def test_batches_and_key_order_do_not_change_pairing(self):
        data = dict(self.data, opposite=-2*self.data["second"], copy=self.data["first"])
        old = {k: x.copy() for k, x in data.items()}
        args = (38, 307)
        full = u.summarize(data, *args)
        with patch.object(u, "_METRICS", 2), patch.object(u, "_BATCH", 17):
            self.assertEqual(full, u.summarize(dict(reversed(list(data.items()))), *args))
        self.assertEqual(full, u.summarize(data, *args))
        self.assertEqual(full["critical"], u.summarize(self.data, *args)["critical"])
        results = full["contrasts"]
        self.assertEqual(results["copy"], results["first"])
        np.testing.assert_allclose(results["opposite"]["adjusted"],
                                   [-2*x for x in reversed(results["second"]["adjusted"])])
        for k in data:
            np.testing.assert_array_equal(data[k], old[k])

    def test_degenerate_differences_are_not_evidence(self):
        constants = {str(v): np.full((3, 4), v) for v in (0, 0.1, -7)}
        result = u.summarize(constants, 3, draws=89)
        self.assertIsNone(result["critical"])
        self.assertEqual(result["inferable_count"], 0)
        for k, info in result["contrasts"].items():
            self.assertEqual(info["mean"], float(k))
            self.assertEqual(info["se"], 0)
            self.assertFalse(info["inferable"])
            self.assertIsNone(info["adjusted"])
            self.assertIsNone(info["marginal"])
        mixed = u.summarize({**constants, **self.data}, 3, draws=89)
        self.assertEqual(mixed["critical"], u.summarize(self.data, 3, draws=89)["critical"])
        self.assertEqual(mixed["inferable_count"], len(self.data))

    def test_constant_resamples_even_for_variable_data(self):
        # Find a seed giving the same path mean in both very small resamples.
        for seed in range(100):
            rng = np.random.Generator(np.random.PCG64(np.random.SeedSequence(seed).spawn(2)[0]))
            a, b = rng.integers(2, size=(2, 2), dtype=np.int64).sum(1)
            if a == b:
                break
        self.assertEqual(a, b)
        info = u.summarize({"tiny": [[0, 0], [1, 1]]}, seed, draws=2)["contrasts"]["tiny"]
        self.assertEqual(info["mean"], .5)
        self.assertFalse(info["inferable"])
        self.assertIsNone(info["adjusted"])

    def test_reject_bad_inputs(self):
        valid = self.data["first"]
        for item in (None, {}, {5: valid}, {" ": valid}, {"a": valid, "b": valid.T},
                     {"a": valid.ravel()}, {"a": valid[:1]}, {"a": valid[:, :1]},
                     {"a": valid > 1}, {"a": valid.astype(complex)},
                     {"a": np.full((2, 2), np.nan)}, {"a": np.full((2, 2), np.inf)}):
            with self.subTest(key=str(item)), self.assertRaises(ValueError):
                u.summarize(item, 5, draws=10)
        for seed, draws, level in ((True, 20, .9), (-1, 20, .9), (1, 1, .9),
                                   (1, 2.5, .9), (1, 20, 1), (1, 20, 0),
                                   (1, 20, float("nan"))):
            with self.subTest(values=(seed, draws, level)), self.assertRaises(ValueError):
                u.summarize(self.data, seed, draws, level)


if __name__ == "__main__":
    unittest.main()
