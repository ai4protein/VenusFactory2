"""Oracle checks on the entire crossed bootstrap and conservative decisions."""
import copy
from fractions import Fraction
import unittest
import numpy as np

import panel_inference as a


def panel(key):
    n, m, _ = a.PANELS[key]
    return a.Frame(key, tuple(x % m for x in range(n)),
                   tuple((x % m == 1) or x % 13 == 0 for x in range(n)))


def matrix(frame):
    return np.random.default_rng(123).integers(-384, 385, size=(12, len(frame.venues), 32), dtype=np.int64)


class Paired(unittest.TestCase):
    def test_weights(self):
        for name in a.PANELS:
            frame = panel(name)
            effects = matrix(frame)
            for sensitivity in (False, True):
                total, denominator = frame.means(effects, sensitivity)
                parts = frame.partitions(sensitivity)
                for k in range(32):
                    manual = sum(Fraction(sum(int(effects[j, x, k]) for x in g), len(g))
                                 for g in parts for j in range(12)) / (384 * 12 * len(parts))
                    self.assertEqual(manual, Fraction(int(total[k]), denominator))
        self.assertFalse(np.array_equal(panel("same").indices()[1][0], panel("other").indices()[1][0]))
        np.testing.assert_array_equal(panel("same").indices()[0], panel("other").indices()[0])

    def test_bad_frame(self):
        f = panel("same")
        with self.assertRaises(ValueError):
            a.Frame("other", f.venues, f.overlaps)
        with self.assertRaises(ValueError):
            a.Frame("same", f.venues, tuple(True for _ in f.venues))
        for x in (matrix(f).astype(float), matrix(f)[1:], matrix(f) * 90):
            with self.assertRaises(ValueError):
                f.cells(x)
        with self.assertRaises(ValueError):
            a.frequency(np.full((4, 3), 3, dtype=np.int64))

    def test_both_axes(self):
        X = np.arange(5 * 9 * 7, dtype=np.int64).reshape(5, 9, 7) - 100
        W, J = a.draw(5, 17, 221), a.draw(9, 12, 221)
        one, two, both = a.bootstrap(X, (W, J), stride=14)
        for k in range(len(W)):
            np.testing.assert_array_equal(one[k], X[W[k]].sum(axis=(0, 1)))
            np.testing.assert_array_equal(two[k], X[:, J[k]].sum(axis=(0, 1)))
            np.testing.assert_array_equal(both[k], X[W[k]][:, J[k]].sum(axis=(0, 1)))
        self.assertEqual(a.ORDER[0], (a.DRAWS * 5) // (100 * 64))

    def test_one_trial(self):
        frame = panel("same")
        X = matrix(frame)
        # Zero, +1 unit and +2 units. Only the latter exceeds .005 for magnitude tests.
        X[:, :, 0] = 0
        X[:, :, 6] = 1
        X[:, :, 7] = 2
        X[:, :, 8] = 1
        X[:, :, 9] = 3
        X[:, 1::49, 9] = 0
        X[:, :, 10] = -1
        X[:, :, 11] = 0
        X[0, :, 11] = 192
        result, series = a.analyze(frame, X)
        rows = result["rows"]
        self.assertEqual(len(rows), 32)
        self.assertTrue(rows[0]["zero_or_sign_change"])
        self.assertEqual([rows[i]["qualifies"] for i in (0, 6, 7, 8, 9, 10, 11)],
                         [False, False, True, True, True, False, False])
        self.assertFalse(rows[11]["drop_writer"]["positive"])
        self.assertEqual(rows[11]["writers"]["familywise_lower"], 0.0)
        self.assertLess(result["retained_venues"], result["venues"])
        rng = np.random.default_rng(250511)
        writers = rng.integers(12, size=(50_000, 12), dtype=np.int64)
        journals = np.random.default_rng(250512).integers(49, size=(50_000, 49), dtype=np.int64)
        cells, unit = frame.cells(X)
        denom = unit * 12 * 49
        for s in (0, 1, 25000, 49999):
            manual = cells[writers[s]][:, journals[s]].sum(axis=(0, 1))
            np.testing.assert_array_equal(series[2][s], manual)
        for k, row in enumerate(rows):
            for name, values in zip(a.VARIATION, series, strict=True):
                ordered = np.sort(values[:, k])
                for label, idx in zip(("familywise_lower", "lower95", "upper95"), (39, 1250, 48749), strict=True):
                    self.assertEqual(row[name][label], float(Fraction(int(ordered[idx]), denom)))
            for axis, item in enumerate(("drop_writer", "drop_journal")):
                means = [int(np.delete(cells[:, :, k], j, axis=axis).sum()) /
                         (unit * (cells.shape[axis] - 1) * cells.shape[1 - axis])
                         for j in range(cells.shape[axis])]
                self.assertEqual((row[item]["low"], row[item]["high"]), (min(means), max(means)))

    def test_necessary_conjunctions(self):
        all_rows = [dict(group=t.group, test=t.name, qualifies=True) for t in a.TESTS]
        panels = [dict(name=label, rows=copy.deepcopy(all_rows)) for label in a.PANELS]
        self.assertTrue(a.judge(panels)["all"])
        for k, test in enumerate(a.TESTS):
            changed = copy.deepcopy(panels)
            changed[1]["rows"][k]["qualifies"] = False
            conditions = a.judge(changed)
            self.assertFalse(conditions["all"])
            self.assertFalse(conditions[test.group])
            self.assertEqual(conditions["persistence"], test.group == "evolving")
        with self.assertRaises(ValueError):
            a.judge(panels[:1])
