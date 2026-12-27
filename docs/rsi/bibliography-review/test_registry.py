"""Synthetic inventory examples. No article lookups."""
from datetime import date
from unittest.mock import patch
import unittest

import review_index as frame
import tally as t


class Reconcile(unittest.TestCase):
    def test_periods(self):
        self.assertEqual(list(t.YEARS), sorted(frame.DEVELOPMENT+frame.BACKGROUND+frame.ASSESSMENT))
        self.assertEqual(len(frame.DEVELOPMENT), 5)
        self.assertLess(max(frame.DEVELOPMENT), min(frame.ASSESSMENT))
        for i in frame.ASSESSMENT:
            self.assertEqual(frame.role(i), "assessment")
        with self.assertRaises(ValueError):
            frame.role(2025)

    def test_same_id_in_both_halves(self):
        seen = []
        def read(first, last):
            seen.append((first.day,last.day))
            if first != last:
                return dict(total=3, ids=["7","2"])
            return dict(total=2, ids=["7",str(first.day)])
        with patch.object(frame,"LIMIT",2):
            found = frame.union(date(2012,1,1), date(2012,1,2),read)
        self.assertEqual(found, {"1","2","7"})
        self.assertEqual(seen, [(1,2),(1,1),(2,2)])

    def test_irreconcilable_subinterval(self):
        def read(first, last):
            if first != last:
                return dict(total=3, ids=["9","2"])
            return dict(total=2, ids=["7", str(first.day)])
        with patch.object(frame, "LIMIT", 2), self.assertRaises(ValueError):
            frame.union(date(2016,2,28), date(2016,2,29),read)

    def test_cannot_split_day(self):
        with self.assertRaises(ValueError):
            frame.union(date(2015,3,1),date(2015,3,1),lambda a,b:dict(total=10000,ids=[]))

    def test_translation(self):
        expected = t.translation("proteins",(2022,),date(2022,1,1),date(2022,6,30))
        obj = dict(total=2, ids=["9","8"], translation=expected)
        frame.validate(obj,expected)
        for changed in (expected.replace("[MeSH Major Topic]","[Title]"),
                        expected.replace("2022/06/30","2022/07/01"),expected.replace("review","editorial")):
            with self.assertRaises(ValueError):
                frame.validate(obj,changed)

    def test_incomplete_lists(self):
        for ids in (["1"],["1","1"],["23","01"],[2,"3"],["a","2"],["2","3","4"]):
            with self.assertRaises(ValueError):
                frame.validate(dict(ids=ids,total=2,translation="x"),"x")

    def test_earlier_and_repeated(self):
        study = {("proteins",year):set() for year in t.YEARS}
        study["proteins",2013] = {"9","8","7","6","5","4","3","1"}
        study["proteins",2020] = {"1","2"}
        selected, counts = frame.screen(study,[{"1","5"},{"7"}],{t.digest(b"8")})
        self.assertEqual(set(selected["2013"]), {"3","4","6","9"})
        self.assertEqual(selected["2020"], ["2"])
        self.assertEqual(counts["distinct"], 9)
        self.assertEqual(counts["repeated"], 1)
        self.assertEqual(counts["totals"], {"background":4,"development":1,"assessment":0})
        self.assertEqual(counts["by_year"]["2013"]["flow"],
                         {"repeated":1,"known":2,"probe":1,"eligible":4})
        swapped = dict(reversed(list(study.items())))
        self.assertEqual(frame.screen(swapped,[{"1","5"},{"7"}],{t.digest(b"8")}), (selected, counts))


if __name__ == "__main__":
    unittest.main()
