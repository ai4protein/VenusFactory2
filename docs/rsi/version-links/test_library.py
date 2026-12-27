"""Accounting under constrained manual review of bibliographic recommendations."""
import copy
import unittest
from reader import digest, wire
import library as lib


def ex(i,year=2019,proposed=True,correct=False):
    literal = i%3==0
    return dict(q=f"{year}-{i:03}",journal=str(i%3),year=year,literal=literal,
                available=correct or i%2==0,nonempty=proposed,correct=correct,
                features=[float(literal),float(i%7==0),float(i%6)/5]+[.25]*7 if proposed else None)


class Library(unittest.TestCase):
    def test_empty_and_ties(self):
        a = [ex(i,proposed=i>0,correct=i==1) for i in range(10)]
        probs = [0]+[.5]*9
        stats = lib.classify(a,probs)
        self.assertEqual(stats["covered"],1)
        self.assertEqual(stats["missed"],1)
        self.assertEqual(stats["false_match"],0)
        self.assertTrue(stats["cutoff_tie"])
        self.assertEqual(stats["queue"],digest(wire([a[1]["q"]])))
        self.assertEqual(stats,lib.classify(a[::-1],probs[::-1]))
        with self.assertRaises(ValueError):
            lib.classify(a,[.3]*10)

    def test_coverage_bound(self):
        for n in (100,101):
            rows = [ex(i,correct=i==n-1) for i in range(n)]
            score = lib.classify(rows,[0.]*n)
            self.assertEqual(score["room"],1)
            self.assertEqual(score["possible"],n==100)
        empty = lib.classify([ex(i,proposed=False) for i in range(14)],[0.]*14)
        self.assertEqual((empty["reviewed"],empty["errors"]),(0,0))
        self.assertEqual(lib.block([],{}),None)

    def test_invariant_to_later_labels(self):
        rows = [ex(i,y,i>2,i>2 and i%4==0) for y in range(2019,2022) for i in range(40)]
        later = copy.deepcopy(rows)
        for r in later:
            if r["year"]==2021 and r["nonempty"]:
                r["correct"] = not r["correct"]
                r["available"] = True
        a,b = map(lib.analyze,(rows,later))
        self.assertEqual(a["selected"],b["selected"])
        self.assertEqual(a["predictions"],b["predictions"])
        self.assertEqual(a["years"]["2020"],b["years"]["2020"])
        self.assertNotEqual(a["years"]["2021"],b["years"]["2021"])
        for block in a["years"].values():
            d = block["all"]
            self.assertEqual(d["size"],d["absent"]+d["present"])
            self.assertEqual(d["present"],d["present_correct"]+d["present_wrong"]+d["present_empty"])
            self.assertEqual(d["absent"],d["absent_proposed"]+d["absent_empty"])

    def test_source_guards(self):
        rows = [ex(i,y,True,i%3==0) for i,y in enumerate((2019,2020,2021))]
        with self.assertRaises(ValueError):
            lib.analyze(rows+rows[:1])
        with self.assertRaises(ValueError):
            lib.analyze(rows[:2])
        with self.assertRaises(ValueError):
            lib.analyze([dict(rows[0],available=False)]+rows[1:])
