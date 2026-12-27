"""Accounting for search abstentions, tie boundaries and dated eligible sets."""
import unittest
from unittest.mock import patch

import ceilings as c


class Ceilings(unittest.TestCase):
    @staticmethod
    def pair(key, when="2020-03-01"):
        return dict(doc=key, q="q"+key, query=["search"], tokens=["t"+key],
                    asof=when, available=when, year=2020, journal="journal",
                    literal=False, fresh=False)

    @staticmethod
    def result():
        return {m:[] for m in c.METHODS}

    def test_disjoint_errors_and_ties(self):
        a,b = self.pair("30"), self.pair("10")
        full = self.result()
        full["tfidf"] = [(str(i).zfill(2),1.) for i in range(31)]
        full["bm25"] = [("30",1.)]
        rows = [(a,c.evaluate(a,full,31)),(b,c.evaluate(b,self.result(),31))]
        g = c.group(rows)
        m = g["methods"]["tfidf"]
        self.assertEqual((m["empty"],m["wrong"],m["top"][0]),(1,1,0))
        self.assertEqual((m["first_ties"],m["boundary_ties"]),(1,1))
        self.assertEqual((g["different_first"],g["some_abstained"],g["all_abstained"]),(1,1,1))
        self.assertEqual(g["methods"]["bm25"]["mrr10"],"1/2")
        self.assertEqual(m["mrr10"],"0")
        self.assertIsNone(c.group([])["methods"]["tfidf"]["mrr10"])
        full["bm25"] = []
        self.assertFalse(c.evaluate(a,full,31)["reachable"])

    def test_separate_mrr_from_reachability(self):
        lists = self.result()
        lists["tfidf"] = [(str(i).zfill(2),1.) for i in range(11)]
        pairs = [self.pair(f"{i:02}") for i in (0,9,10,11)]
        data = c.group([(r,c.evaluate(r,lists,12)) for r in pairs])
        self.assertEqual(data["methods"]["tfidf"]["mrr10"],"11/40")
        self.assertEqual(data["outside"],1)
        self.assertEqual(data["reranking_room"],2)
        self.assertEqual(data["first_choice_room"],0)
        self.assertEqual(data["recoverable_by_journal"]["tfidf"],dict(journals=1,largest=2))

    def test_cutoff_not_rounded(self):
        miss = self.pair("b")
        r = self.result()
        r["edit"] = [("a",1.),("b",.5)]
        item = (miss,c.evaluate(miss,r,2))
        empty = (miss,c.evaluate(miss,self.result(),2))
        self.assertTrue(c.group([item]+[empty]*99)["threshold_possible"])
        self.assertFalse(c.group([item]+[empty]*100)["threshold_possible"])

    def test_dates_and_tied_day(self):
        a,b = self.pair("a"), self.pair("b")
        self.assertEqual(c.analyze([a,b])["groups"]["all"]["candidate_total"],4)
        # Publication year can differ from the first-publication date.
        b["available"]=b["asof"]="2019-12-31"
        self.assertEqual(c.analyze([a,b])["groups"]["all"]["candidate_total"],3)
        b["available"] = "2020-01-01"
        with self.assertRaises(ValueError):
            c.analyze([a,b])
        b["available"] = "20191220"
        with self.assertRaises(ValueError):
            c.analyze([a,b])

    def test_different_wrong_rankings(self):
        def run(wrong):
            pairs = [self.pair(k) for k in "abc"]
            r = self.result()
            r["tfidf"] = [(wrong,1.)]
            with patch.object(c.Index,"top",side_effect=[r,self.result(),self.result()]):
                return c.analyze(pairs)
        x,y = run("b"),run("c")
        self.assertEqual(x["scores"],y["scores"])
        self.assertNotEqual(x["rankings"],y["rankings"])
