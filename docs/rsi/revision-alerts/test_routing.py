"""The reference writing history is shared only at the first generation."""
from collections import Counter
from unittest import TestCase

import routing as r


class Schedule(TestCase):
    def test_balance_and_concurrent_pairs(self):
        names = []
        for g in r.ROUNDS:
            rows = r.groups(g)
            names.extend(name for group in rows for name in group)
            for column in zip(*rows, strict=True):
                self.assertEqual(Counter(v.split("-")[2] for v in column), {a: 3 for a in r.arms(g)})
            if g > 1:
                for b in range(r.BLOCKS):
                    one, two = [r.label(b, a, g) for a in ("matched", "ordinary")]
                    self.assertEqual(sum(one in row and two in row for row in rows), 1)
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(len(names), 153)

    def test_strict_lineage_no_cross_arm_transfer(self):
        rows = []
        for g in r.ROUNDS:
            history = r.histories(rows, g)
            for name, values in history.items():
                b, arm, j = r.decode(name)
                self.assertEqual(j, g)
                self.assertEqual(len(values), g-1)
                self.assertEqual(values, [r.label(b, "shared" if v == 1 else arm, v)
                                          for v in range(1, g)])
            rows.extend(dict(case=k, rule=k) for trio in r.groups(g) for k in trio)
        with self.assertRaises(ValueError):
            r.histories(rows[1:10], 2)

    def test_coordinates(self):
        for key in ("alert36-0-matched-3", "alert36-09-matched-3", "alert36-04-ordinary-1",
                    "alert36-06-shared-2", "edition33-00-matched-4", "alert36-05-paired-4"):
            self.assertRaises(ValueError, r.decode, key)
        self.assertRaises(ValueError, r.groups, True)
        self.assertRaises(ValueError, r.label, False, "shared", 1)
