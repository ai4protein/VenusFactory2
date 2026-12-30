"""Test independent assignment without loading a study article."""
from copy import deepcopy
import unittest

import capacity as c


def papers(offset, count, start, span=5):
    return [[n, start + (n-offset) % span, ["k"+str(n)]] for n in range(offset, offset+count)]


def group(name, offset, early, late, previous=False):
    return [name, previous, papers(offset, early, 2010) + papers(offset+early, late, 2015)]


class TestCapacity(unittest.TestCase):
    def test_blocking(self):
        rows = [group("both", 1, 36, 36), group("teach", 73, 36, 0), group("later", 109, 0, 36)]
        self.assertEqual(c.check(rows), 144)
        a, skipped = c.sample(rows, 36, 5)
        self.assertEqual([v.key for v in a["teach"]], ["teach"])
        self.assertEqual({v.key for v in a["test"]}, {"later", "both"})
        self.assertEqual(skipped, {"teach_journal": 1})
        self.assertEqual(c.describe(a, 36)["test"]["signatures"], 72)
        self.assertEqual(c.sample(list(reversed(rows)), 36, 5)[0], a)

    def test_signature_conflict(self):
        rows = [group("a", 0, 0, 24), group("b", 25, 24, 0), group("c", 49, 25, 0)]
        rows[1][2][-1][2] = rows[0][2][1][2]
        rows[2][2][0][2] = rows[1][2][-1][2]
        a, skipped = c.sample(rows, 24, 2)
        self.assertEqual([v.key for v in a["teach"]], ["c"])
        self.assertEqual(skipped, {"teach_authors": 1})
        self.assertEqual(c.describe(a, 24)["teach"]["n"], 1)

    def test_single_journal_conflict(self):
        rows = [group("a", 0, 0, 36), group("b", 36, 0, 36)]
        rows[0][2][1][2] = rows[0][2][2][2]
        out, skipped = c.sample(rows, 36, 0)
        self.assertEqual([v.key for v in out["test"]], ["b"])
        self.assertEqual(skipped.get("test_authors"), 1)

    def test_priority_and_range(self):
        rows = [group("seen", 0, 0, 60, True), group("outside", 60, 0, 37)]
        a, _ = c.sample(rows, 36, 0, 1)
        self.assertEqual([v.key for v in a["test"]], ["outside"])
        self.assertEqual(c.describe(a, 36)["test"]["outside"], 1)
        a, _ = c.sample(rows, 36, 0, 0)
        self.assertEqual(a, {"teach": [], "test": []})

    def test_impossible(self):
        rows = [group("one", 0, 24, 24), group("two", 50, 24, 24)]
        for bad in (0, 1, 2):
            x = deepcopy(rows)
            x[1][2][2][bad] = (0, 201, [1])[bad]
            with self.assertRaises((ValueError, AssertionError, RuntimeError)):
                c.check(x)
        x = deepcopy(rows)
        x[1][0] = "one"
        with self.assertRaises((ValueError, AssertionError, RuntimeError)):
            c.check(x)

    def test_dates(self):
        rows = [["same", False, papers(1, 36, 2016, 1)],
                ["strict", False, papers(37, 24, 2015, 2)+papers(61, 12, 2018, 2)]]
        picked, _ = c.sample(rows, 36, 0)
        self.assertEqual(c.describe(picked, 36)["test"]["strict_last"], 1)
        with self.assertRaises((ValueError, AssertionError, RuntimeError)):
            c.describe({"teach": picked["test"], "test": []}, 36)


if __name__ == "__main__":
    unittest.main()
