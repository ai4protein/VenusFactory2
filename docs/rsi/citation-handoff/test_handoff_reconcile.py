"""Metadata-only checks for the date-range exception."""
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import handoff_reconcile as audit


class Amendment(unittest.TestCase):
    def test_split_once(self):
        n = audit.counts.read_counts()[2018]
        original = list(audit.windows(2018, n))
        revised = list(audit.grid(2018, n))
        self.assertEqual(set(original) - set(revised), {(audit.LO, audit.HI)})
        self.assertEqual(set(revised) - set(original), set(audit.dates(audit.LO, audit.HI)))
        self.assertEqual(len(revised), len(original) + 1)
        for (_, a), (b, _) in zip(revised, revised[1:]):
            self.assertEqual(a + timedelta(1), b)
        self.assertEqual(len(audit.prefix()), 22)

    def page(self, dates):
        rows = [dict(id=str(100 + j), source="MED", firstPublicationDate=str(day))
                for j, day in enumerate(dates)]
        return audit.pack(dict(request={"queryString": "q"}, hitCount=len(rows),
                               resultList={"result": rows}))

    def test_missing_and_outside_are_kept_only_for_exclusion(self):
        lo, hi = audit.LO, audit.HI
        days = ["", lo - timedelta(1), lo, hi, hi + timedelta(1)]
        n, rows, bad = audit.project(self.page(days), "q", lo, hi)
        self.assertEqual((n, bad), (5, 3))
        with TemporaryDirectory() as d:
            p = Path(d) / "cache"
            audit.write(p, rows)
            r = {"count": 5, "withheld": bad, "projection": audit.digest(p.read_bytes())}
            flagged = audit.read_leaf(r, p, lo, hi)
            self.assertEqual([v["withheld"] for v in flagged], [True, True, False, False, True])
            self.assertEqual(len(set(v["i"] for v in flagged)), 5)
            with self.assertRaises(ValueError):
                audit.read_leaf(r, p, lo, hi, True)
            with self.assertRaises(ValueError):
                audit.read_leaf(dict(r, withheld=2), p, lo, hi)

    def test_new_corruptions_still_stop(self):
        with self.assertRaises(ValueError):
            audit.project(self.page(["2020-02-30"]), "q", audit.LO, audit.HI)
        with self.assertRaises(ValueError):
            audit.project(self.page([audit.LO]), "other", audit.LO, audit.HI)


if __name__ == "__main__":
    unittest.main()
