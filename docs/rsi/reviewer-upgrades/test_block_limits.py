"""Synthetic checks against direct, unpacked crossed resampling."""

from copy import deepcopy
from fractions import Fraction
import json
import random
import unittest

from block_limits import summarize


def direct(matrix, sizes, unit, seed, family, draws):
    """Independent reference using Cartesian products of the sampled indices."""
    all_blocks = range(8)
    all_journals = range(sum(sizes))
    rng = random.Random(seed)

    def average(blocks, journals):
        raw = sum(matrix[b][j] for j in journals for b in blocks)
        return Fraction(raw * 10_000, unit * len(blocks) * len(journals))

    journals, blocks, crossed = [], [], []
    for _ in range(draws):
        b = [rng.randrange(8) for _ in all_blocks]
        j = [rng.randrange(sizes[0]) for _ in range(sizes[0])]
        j += [rng.randrange(sizes[1]) + sizes[0] for _ in range(sizes[1])]
        journals.append(average(all_blocks, j))
        blocks.append(average(b, all_journals))
        crossed.append(average(b, j))

    def lower(values):
        ordered = sorted(values)
        index = Fraction(draws - 1, family * 20)
        pos = int(index)
        return ordered[pos] + (ordered[pos + 1] - ordered[pos]) * (index - pos)

    limits = [lower(values) for values in (journals, blocks, crossed)]
    return {
        "mean": float(average(all_blocks, all_journals)),
        "periods": [float(average(all_blocks, group))
                    for group in (all_journals[:sizes[0]], all_journals[sizes[0]:])],
        "blocks": [float(average([i], all_journals)) for i in all_blocks],
        "omit": [float(average([k for k in all_blocks if i != k], all_journals))
                 for i in all_blocks],
        "lower_journals": float(limits[0]),
        "lower_blocks": float(limits[1]),
        "lower_both": float(limits[2]),
        "positive": min(limits) > 0,
    }


def run(panels, sizes=(2, 3), **settings):
    options = dict(unit=10_000, seed=1243, family=3, draws=137)
    options.update(settings)
    return summarize(panels, sizes, **options)


class BlockLimits(unittest.TestCase):
    def test_direct_reference_and_shared_indices(self):
        rng = random.Random(29)
        panels = {str(k): [[rng.randrange(-500, 501) for _ in range(9)] for _ in range(8)]
                  for k in range(4)}
        panels["zero"] = [[0] * 9 for _ in range(8)]
        panels["positive"] = [[1000 + x for x in row] for row in panels["0"]]
        original = deepcopy(panels)
        state = random.getstate()
        sizes = (7, 2)
        params = dict(unit=1234, seed=7729, family=6, draws=307)
        got = summarize(panels, sizes, **params)
        self.assertEqual(got, {k: direct(v, sizes, **params) for k, v in panels.items()})
        self.assertEqual(got, summarize(dict(reversed(panels.items())), sizes, **params))
        self.assertEqual(got, json.loads(json.dumps(got, allow_nan=False)))
        self.assertEqual(original, panels)
        self.assertEqual(state, random.getstate())

    def test_unequal_period_sizes_and_leave_one_block(self):
        matrix = [[b, b + 5, b + 5, b + 5, b + 5] for b in range(8)]
        result = run({"x": matrix}, (1, 4))["x"]
        self.assertEqual(result["periods"], [3.5, 8.5])
        self.assertEqual(result["mean"], 7.5)
        self.assertEqual(result["blocks"], list(range(4, 12)))
        self.assertEqual(result["omit"], [(60 - x) / 7 for x in range(4, 12)])
        self.assertEqual(result["lower_journals"], result["mean"])
        self.assertEqual(result["lower_blocks"], result["lower_both"])
        self.assertLess(result["lower_blocks"], result["mean"])
        self.assertTrue(result["positive"])

    def test_journal_and_block_axes_are_not_interchangeable(self):
        matrix = [[-100, 0, 50, 60, 70] for _ in range(8)]
        result = run({"x": matrix})["x"]
        self.assertEqual(result["mean"], 16)
        self.assertEqual(result["lower_blocks"], 16)
        self.assertEqual(result["lower_journals"], result["lower_both"])
        self.assertLess(result["lower_journals"], 0)
        self.assertFalse(result["positive"])

    def test_exact_interpolation_sign_under_cancellation(self):
        # Seed 2 selects the first journal twice and then the second twice.
        # The interpolated numerator cancels except for the one-tick change.
        huge = 10**90
        for tick in (-1, 0, 1):
            matrix = [[-huge, 19 * huge + tick, 0] for _ in range(8)]
            params = dict(unit=20 * huge, seed=2, family=1, draws=2)
            got = run({"x": matrix}, (2, 1), **params)["x"]
            self.assertEqual(got, direct(matrix, (2, 1), **params))
            self.assertEqual(got["positive"], tick > 0)
            self.assertEqual(got["lower_both"], float(Fraction(50 * tick, 3 * huge)))

    def test_default_draws_and_zeros(self):
        result = summarize({"x": [[0, 0] for _ in range(8)]}, (1, 1), 1, 0, 1)["x"]
        self.assertFalse(result["positive"])
        for key in ("mean", "lower_both", "lower_blocks", "lower_journals"):
            self.assertEqual(result[key], 0)

    def test_full_width_arbitrary_integers_and_integer_rank(self):
        big = 2**76
        panels = {str(k): [[big * ((j + 3*b + k) % 5 - 2) for j in range(194)]
                           for b in range(8)] for k in range(3)}
        sizes = (112, 82)
        params = dict(unit=big * 2, seed=0, family=2, draws=41)
        expected = {k: direct(v, sizes, **params) for k, v in panels.items()}
        self.assertEqual(run(panels, sizes, **params), expected)

    def test_invalid_shapes_keys_and_values(self):
        matrix = [[1] * 5 for _ in range(8)]
        for panels in (None, [], {}, {1: matrix}, {" ": matrix}, {"x": matrix[:7]},
                       {"x": matrix + [matrix[0]]}, {"x": tuple(matrix)}, {"x": None},
                       {"x": [tuple(row) for row in matrix]}, {"x": matrix[:7] + [[1] * 4]}):
            with self.assertRaises(ValueError):
                run(panels)
        for x in (False, True, 1.0, "1", None, [], float("nan")):
            matrix[7][4] = x
            with self.assertRaises(ValueError):
                run({"x": matrix})

    def test_invalid_settings(self):
        panels = {"x": [[0] * 5 for _ in range(8)]}
        for sizes in (None, [2, 3], (5,), (1, 1, 3), (0, 5), (-1, 6),
                      (2, 4), (True, 4), (2, 3.0)):
            with self.assertRaises(ValueError):
                run(panels, sizes)
        for key in ("seed", "unit", "family", "draws"):
            for bad in [True, 1.0, None, "5"] + ([] if key == "seed" else [0, -1]):
                with self.assertRaises(ValueError):
                    run(panels, **{key: bad})
        with self.assertRaises(ValueError):
            run(panels, draws=1)


if __name__ == "__main__":
    unittest.main()
