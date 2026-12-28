"""Synthetic checks for paired, journal-level descriptive intervals."""
from copy import deepcopy
import json
import math
import random
from statistics import mean, quantiles, stdev
import unittest

from contrast import compare


class JournalContrast(unittest.TestCase):
    def test_aggregate_lines_before_counting_and_deleting(self):
        data = {"change": [[3, 0, 0, 3], [0, -3, 0, 3], [0, 0, 0, 3]]}
        previous = deepcopy(data)
        summary = compare(data)
        self.assertEqual(previous, data)
        self.assertEqual(json.loads(json.dumps(summary, allow_nan=False)), summary)
        row = summary["change"]
        self.assertEqual(row["journals"], 4)
        self.assertEqual(row["lines"], [1.5, 0.0, 0.75])
        journals = [1, -1, 0, 3]
        self.assertEqual(row["mean"], mean(journals))
        self.assertEqual(row["sd"], round(stdev(journals), 10))
        drop = [mean(journals[:i] + journals[i+1:]) for i in range(4)]
        self.assertEqual(row["leave_shift"], max(abs(x - mean(journals)) for x in drop))
        self.assertEqual((row["positive"], row["tied"], row["negative"]), (2, 1, 1))

    def test_full_sorted_reference_and_common_draws(self):
        # Three lines x, 2x, -x give 2x/3 within each journal. Use a
        # nonuniform grid so the two percentiles require interpolation.
        numbers = [(-2)**i for i in range(17)]
        n, scale = len(numbers), 65536
        x = [v / scale for v in numbers]
        lines = [x, [2*v for v in x], [-v for v in x]]
        data = {"first": lines, "reverse": [[-v for v in row] for row in lines],
                "permuted": [row[::-1] for row in lines]}
        before = random.getstate()
        out = compare(data)
        self.assertEqual(before, random.getstate())
        self.assertEqual(out, compare(dict(reversed(list(data.items())))))
        self.assertEqual(out["reverse"]["lower"], -out["first"]["upper"])
        self.assertEqual(out["reverse"]["upper"], -out["first"]["lower"])

        rng = random.Random(72191)
        draws = {"first": [], "permuted": []}
        for _ in range(20000):
            indices = [rng.randrange(n) for _ in range(n)]
            draws["first"].append(sum(numbers[i] for i in indices))
            draws["permuted"].append(sum(numbers[-1-i] for i in indices))
        for key, sample in draws.items():
            ordered = sorted(sample)
            self.assertNotEqual(ordered[124], ordered[125])
            self.assertNotEqual(ordered[-126], ordered[-125])
            # Inclusive quantiles use p*(B-1); retain every replicate here
            # as an independent check on the production tail heaps.
            cut = quantiles(sample, n=160, method="inclusive")
            for name, point in (("lower", cut[0]), ("upper", cut[-1])):
                self.assertEqual(out[key][name], round(2 * point / (3 * n * scale), 10))

    def test_no_resampling_inside_journals_or_rounding_before_sign(self):
        data = {
            "cancellation": [[4, -4], [-4, 4], [0, 0]],
            "tiny": [[1e-12, -1e-12]] * 3,
            "flat": [[4, 4]] * 3,
            "ends": [[-4, 4]] * 3,
        }
        out = compare(data)
        for key, value in (("cancellation", 0), ("flat", 4)):
            row = out[key]
            self.assertEqual((row["lower"], row["mean"], row["upper"]), (value,) * 3)
            self.assertEqual((row["sd"], row["leave_shift"]), (0, 0))
        self.assertEqual(out["cancellation"]["tied"], 2)
        tiny = out["tiny"]
        self.assertEqual((tiny["lower"], tiny["mean"], tiny["upper"]), (0, 0, 0))
        self.assertEqual((tiny["positive"], tiny["negative"], tiny["tied"]), (1, 1, 0))
        self.assertEqual(out["ends"]["leave_shift"], 4)
        self.assertEqual((out["ends"]["lower"], out["ends"]["upper"]), (-4, 4))

    def test_invalid_inputs(self):
        ok = [[0, 0]] * 3
        for bad in (None, {}, [], {1: ok}, {"a": None}, {"a": tuple(ok)},
                    {"a": ok[:2]}, {"a": ok + [[1, 2]]}, {"a": [[], [], []]},
                    {"a": [[0]] * 3}, {"a": [(0, 0)] * 3},
                    {"a": [[0, 0], [1, 2, 3], [1, 2]]},
                    {"a": ok, "b": [[0, 0, 0]] * 3}):
            with self.assertRaises(ValueError):
                compare(bad)
        for bad in (None, True, "1", 4.000001, -5, math.inf, -math.inf, math.nan, 1j):
            with self.assertRaises(ValueError):
                compare({"a": ok, "b": [[bad, 0], [1, 2], [0, 0]]})


if __name__ == "__main__":
    unittest.main()
