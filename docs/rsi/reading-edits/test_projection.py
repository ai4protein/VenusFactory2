"""Calendar, feature and split checks on synthetic documents."""
import copy
from io import BytesIO
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import projection as p


def synthetic():
    data = []
    for year in (2000, 2001, 2005, 2008, 2012, 2013):
        for j in range(8):
            for _ in range(9):
                data.append([year, j])
    rows = [[str(i+1), ("first" if i % 2 else "other"), "sample body " + str(i)]
            for i in range(len(data))]
    return rows, data


class Projection(unittest.TestCase):
    def test_boundaries(self):
        self.assertEqual(list(map(p.period, [2000, 2001, 2004, 2005, 2007, 2011, 2012, 2013])),
                         [0, 1, 1, 2, 3, 3, 4, 5])
        with self.assertRaises(ValueError):
            p.period(2016)

    def test_journals_and_tails(self):
        rows, dates = synthetic()
        base, pools, tails = p.partition(rows, dates)
        self.assertEqual(len(base), 72)
        self.assertEqual(tails, [[1]*8]*5)
        assigned = {}
        seen = set(base)
        for w, wave in enumerate(pools, 1):
            for s, stream in enumerate(wave):
                self.assertEqual(len(stream), 1)
                for i in stream[0]:
                    self.assertNotIn(i, seen)
                    seen.add(i)
                    year, j = dates[i]
                    self.assertEqual(w, p.period(year))
                    self.assertEqual(assigned.setdefault(j, s), s)

    def test_no_lookahead(self):
        rows, dates = synthetic()
        labels = {x[0] for x in rows[::2]}
        original, info = p.materialize(rows, labels, dates)
        changed = copy.deepcopy(rows)
        for i, (year, _) in enumerate(dates):
            if year == 2013:
                changed[i][2] = "replaced entirely"
        future = {x[0] for x,d in zip(rows, dates) if d[0] > 2000}
        shuffled, _ = p.materialize(rows, labels ^ future, dates)
        modified, other = p.materialize(changed, labels, dates)
        self.assertEqual(original[:-1], modified[:-1])
        self.assertEqual(info["grouping"], other["grouping"])
        for left, right in zip(original, shuffled):
            for a, b in zip(left, right):
                for x, y in zip(a[0], b[0]):
                    self.assertEqual(x[:-1], y[:-1])
                    self.assertNotEqual(x[-1], y[-1])

    def test_earlier_row_wins(self):
        self.assertEqual(p.rank([[0]*6 for _ in range(8)]),
                         [[7-i]*6 for i in range(8)])

    def test_only_doc_membership(self):
        raw = BytesIO()
        with ZipFile(raw, "w") as z:
            z.writestr(p.FLAGS, b"1\tignored\n"*17288)
        data = raw.getvalue()
        with patch.object(p, "SHA", p.digest(data)):
            self.assertEqual(p.annotations(data, [["1"], ["2"]]), {"1"})
            with self.assertRaises(ValueError):
                p.annotations(data, [["2"]])
