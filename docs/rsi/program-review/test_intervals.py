"""Synthetic tests for the conditional, paired journal bootstrap."""

from copy import deepcopy
from fractions import Fraction
import json
import random
import unittest

from intervals import summarize


ARMS = ("matched", "reassigned", "absent")
KEYS = ("step_1", "step_2", "step_3", "step_4", "vs_reassigned", "vs_absent")


def constant(n):
    return {a: [[[1] * n for _ in range(5)] for _ in range(3)] for a in ARMS}


def reference(raw, sizes):
    """Aggregate the original integer loss tables on each draw, then contrast."""
    n = sum(sizes)
    rng = random.Random(72191)
    arrays = [[] for _ in KEYS]
    for _ in range(20_000):
        indices = []
        for size in sizes:
            lo = len(indices)
            indices.extend(rng.randrange(lo, lo + size) for _ in range(size))

        def total(arm, generation):
            return sum(line[generation][i] for line in raw[arm] for i in indices)

        losses = [total("matched", g) for g in range(5)]
        effects = [losses[g - 1] - losses[g] for g in range(1, 5)]
        for control in ("reassigned", "absent"):
            effects.append(losses[1] - losses[4] - total(control, 1) + total(control, 4))
        for values, effect in zip(arrays, effects, strict=True):
            values.append(effect)
    # Exact fractional rank (19999 / 120). Fixture inputs use 1/4096 units.
    k, r = divmod(19_999, 120)
    bounds = []
    for values in arrays:
        values.sort()
        lower = values[k] * (120 - r) + values[k + 1] * r
        bounds.append(lower * 10_000 / (120 * n * 3 * 4096))
    return bounds


class TestIntervals(unittest.TestCase):
    def test_joint_resampling_matches_integer_reference(self):
        rng = random.Random(812)
        sizes = [2, 3, 5, 1]
        raw = {a: [[[rng.randrange(4097) for _ in range(sum(sizes))]
                    for _ in range(5)] for _ in range(3)] for a in ARMS}
        for arm in ARMS:
            for line in raw[arm]:
                line[0] = raw["matched"][0][0].copy()
        scores = {arm: [[[v / 4096 for v in row] for row in line] for line in lines]
                  for arm, lines in raw.items()}
        before = deepcopy(scores)
        state = random.getstate()
        result = summarize(scores, sizes)
        self.assertEqual(scores, before)
        self.assertEqual(random.getstate(), state)
        self.assertEqual(result, json.loads(json.dumps(result, allow_nan=False)))
        self.assertEqual(result["seed"], 72191)
        self.assertEqual(result["resamples"], 20_000)
        self.assertEqual(result["lower_probability"], 0.05 / 6)
        self.assertEqual(result["sizes"], sizes)
        self.assertEqual(set(result["contrasts"]), set(KEYS))
        exact=summarize(raw,sizes,unit=4096)
        for name, lower in zip(KEYS, reference(raw, sizes), strict=True):
            self.assertAlmostEqual(exact["contrasts"][name]["lower"], lower, places=10)
            self.assertAlmostEqual(result["contrasts"][name]["lower"], lower, places=10)

    def test_journals_have_equal_weight_and_strata_keep_their_sizes(self):
        scores = constant(7)
        for line in scores["matched"]:
            for g in range(1, 5):
                line[g] = [1 - Fraction(g, 8)] + [1] * 6
        result = summarize(scores, [1, 2, 1, 3])
        self.assertTrue(result["sustained"])
        self.assertTrue(result["stable"])
        for name in KEYS:
            row = result["contrasts"][name]
            target = 10_000 / 56 * (3 if name.startswith("vs_") else 1)
            for value in [row["mean"], row["lower"], *row["lines"], *row["omit"]]:
                self.assertAlmostEqual(value, target)

    def test_omitting_a_line_can_reverse_a_positive_control_contrast(self):
        scores = constant(4)
        for i, line in enumerate(scores["matched"]):
            for g in range(1, 5):
                line[g] = [(24 - (i + 1) * (g - 1)) / 32] * 4
        scores["reassigned"][0][4] = [17 / 32] * 4
        result = summarize(scores, [1] * 4)
        row = result["contrasts"]["vs_reassigned"]
        self.assertEqual(row["lines"], [-3750, 1875, 2812.5])
        self.assertEqual(row["omit"], [2343.75, -468.75, -937.5])
        self.assertEqual(row["mean"], 312.5)
        self.assertTrue(result["sustained"])
        self.assertFalse(result["stable"])

    def test_zero_is_not_positive_and_second_control_matters(self):
        scores = constant(4)
        for line in scores["matched"]:
            for g in range(1, 5):
                line[g] = [1 - g / 8] * 4
        scores["absent"] = deepcopy(scores["matched"])
        result = summarize(scores, [1] * 4)
        self.assertEqual(result["contrasts"]["vs_absent"]["lower"], 0)
        self.assertFalse(result["sustained"])
        self.assertFalse(result["stable"])

    def test_a_single_regression_blocks_sustained_gains(self):
        scores = constant(4)
        for line in scores["matched"]:
            line[1:] = [[v] * 4 for v in (.875, .5, .625, .25)]
        result = summarize(scores, [1] * 4)
        self.assertTrue(result["stable"])
        self.assertFalse(result["sustained"])
        self.assertEqual(result["contrasts"]["step_3"]["lower"], -1250)

    def test_positive_means_are_not_enough_when_lower_limit_is_zero(self):
        scores = constant(8)
        for line in scores["matched"]:
            line[1][0] = .875
            for g in range(2, 5):
                line[g] = [x - .125 for x in line[g - 1]]
        result = summarize(scores, [2] * 4)
        self.assertTrue(all(v["mean"] > 0 for v in result["contrasts"].values()))
        self.assertEqual(result["contrasts"]["step_1"]["lower"], 0)
        self.assertFalse(result["sustained"])
        self.assertTrue(result["stable"])

    def test_rejects_wrong_shapes_and_invalid_losses(self):
        scores = constant(4)
        for sizes in (None, [1] * 3, [1] * 5, [True, 1, 1, 1], [1, 0, 2, 1],
                      [1.0, 1, 1, 1], [2, 1, 1, 1], [1, -1, 2, 2]):
            with self.assertRaises(ValueError):
                summarize(scores, sizes)
        for bad in (None, {}, {**scores, "extra": []}, {**scores, "matched": []},
                    {**scores, "absent": [[], [], []]}):
            with self.assertRaises(ValueError):
                summarize(bad, [1] * 4)
        for v in (True, float("nan"), float("inf"), -1e-10, 1.01, "0", None, [1]):
            scores["absent"][2][4][3] = v
            with self.assertRaises(ValueError):
                summarize(scores, [1] * 4)


if __name__ == "__main__":
    unittest.main()
