"""Synthetic checks against integer sums and independent random draws."""
from copy import deepcopy
from random import Random
from unittest import TestCase

from intervals import contrasts


def reference(rows, seed):
    # Data are in integer ticks on a common binary grid. Accumulate all three
    # writers together and convert to a scaled mean only after summation.
    n = len(rows)
    rng = Random(seed)
    totals = [sum(row) for row in rows]
    draws = sorted(sum(totals[rng.randrange(n)] for _ in range(n)) for _ in range(20000))

    def mean(total, count):
        return round(total/(count*2**20), 9)

    total = sum(totals)
    return dict(gain=mean(total, n*3),
                interval=[mean(draws[500], n*3), mean(draws[19499], n*3)],
                writers=[mean(sum(row[i] for row in rows), n) for i in range(3)],
                drop=[mean(total-max(totals), (n-1)*3), mean(total-min(totals), (n-1)*3)])


class IntervalTests(TestCase):
    def test_both_task_seeds_and_shared_indices(self):
        # Distinct draw totals at adjacent percentile indices expose off-by-one errors.
        ticks = {"first": [[11**i-3, 11**i+1, 11**i+2] for i in range(10)],
                 "second": [[i**3, 7*i, -i**4] for i in range(10)]}
        series = {k: [[x/2**20 for x in row] for row in rows] for k, rows in ticks.items()}
        saved = deepcopy(series)
        for task, seed in (("act", 615901), ("ias", 615902)):
            expected = {name: reference(rows, seed) for name, rows in ticks.items()}
            self.assertEqual(contrasts(task, series), expected)
            self.assertEqual(contrasts(task, dict(reversed(list(series.items())))), expected)
        self.assertEqual(series, saved)
        self.assertEqual(contrasts("act", series)["first"]["interval"], [0.53909111, 698.789470673])

    def test_keep_writers_together_and_drop_whole_groups(self):
        series = {"fixed": [[6.0, -4.0, 1.0], [-2.0, 5.0, 0.0]],
                  "vary": [[-4.0, 0.0, 1.0], [0.0, 3.0, 6.0]]}
        results = contrasts("ias", series)
        self.assertEqual(results["fixed"], dict(gain=1.0, interval=[1.0, 1.0],
                                                writers=[2.0, 0.5, 0.5], drop=[1.0, 1.0]))
        self.assertEqual(results["vary"], dict(gain=1.0, interval=[-1.0, 3.0],
                                               writers=[-2.0, 1.5, 3.5], drop=[-1.0, 3.0]))

    def test_accurate_sums_with_cancellation(self):
        series = {"within": [[1e16, 1.0, -1e16]]*3,
                  "between": [[1e16]*3, [1.0]*3, [-1e16]*3],
                  "drop": [[1e16]*3, [1.0]*3, [0.0]*3]}
        results = contrasts("act", series)
        self.assertEqual(results["within"]["interval"], [0.333333333]*2)
        self.assertEqual(results["between"]["writers"], [0.333333333]*3)
        self.assertEqual(results["between"]["gain"], 0.333333333)
        self.assertEqual(results["drop"]["drop"][0], 0.5)

    def test_reject_malformed_and_unpaired_data(self):
        ok = [[1.0, 0.0, -1.0]]*2
        for task in ("other", "ACT", None, 0, []):
            with self.assertRaises(ValueError):
                contrasts(task, {"x": ok})
        for data in (None, [], {}, {1: ok}, {"": ok}, {"x": []}, {"x": ok[:1]},
                     {"x": ok, "y": ok + ok}, {"x": tuple(ok)}, {"x": [tuple(ok[0])]*2},
                     {"x": [ok[0], [1.0, 2.0]]}, {"x": [ok[0]*2]*2}):
            with self.assertRaises(ValueError):
                contrasts("act", data)
        for value in (True, 1, None, "0", float("nan"), float("inf"), -float("inf")):
            with self.assertRaises(ValueError):
                contrasts("ias", {"x": [ok[0], [1.0, 2.0, value]]})
