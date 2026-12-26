"""Hand calculations and independent paired reconstruction on synthetic offers."""
from fractions import Fraction
from random import Random
import unittest
from scripts.evidence_lab import lineage_matching as m


def invented():
    rng=Random(634)
    n=61
    def array():
        return {arm:{p:[[rng.randrange(2*m.BOUNDARY) for _ in range(n)] for g in range(5)]
                     for p in m.PATHS} for arm in m.study.run.ARMS}
    ledger={}
    for p in m.PATHS:
        for arm in m.study.run.ARMS:
            ledger[p+"-"+arm]=[{"retained":{"gate":[-50, rng.randrange(101), rng.randrange(-60,61)]}}
                               for _ in range(5)]
    return {"groups":n,"offered":array(),"credit":array()}, {"histories":ledger}


class MatchedTest(unittest.TestCase):
    def test_same_frequency(self):
        v=[-50,0,100]
        def terms(marks):
            row=m.make_row("1",1,"g1",("fixed","low"),v,marks)
            return m.summarize_stratum(row,v)
        correct=terms([1,0,0])
        wrong=terms([0,0,1])
        self.assertEqual(correct["actual"],50)
        self.assertEqual(wrong["actual"],-100)
        self.assertEqual(correct["expected"],wrong["expected"])
        self.assertEqual(correct["selection"],Fraction(200,3))
        self.assertEqual(correct["selection"],wrong["best"])
        self.assertEqual(wrong["selection"],correct["worst"])
        self.assertEqual(terms([1,1,1])["selection"],0)
        self.assertEqual(m.center([0,0,0]),m.center([1,1,1]))
        self.assertNotEqual(m.center([1,0,0]),m.center([0,0,1]))

    def test_boundary_and_own_offers(self):
        packet={}
        for p in m.PATHS:
            for arm in m.study.run.ARMS:
                for g,x in enumerate([0,-1,800000,800001],2):
                    packet[f"{p}-{arm}-{g}"]=([x,0],[0,0],[1,2],None)
        result=m.strata(packet,"1")
        self.assertTrue(all(len(l)==11 for l in result.values()))
        self.assertEqual(result["fixed","low"][0][0],[800000,0])
        self.assertEqual(result["fixed","high"][0][0],[800001,0])

    def test_pairing_and_admission(self):
        scores,ledger=invented()
        rows,matrices,result=m.attribute(scores,ledger)
        estimates=m.estimate(matrices,draws=403)
        check=m.interval_check.verify(rows,estimates,draws=403)
        self.assertLess(check["max_abs_error"],1e-11)
        self.assertEqual(len(rows),7680)
        self.assertEqual(result["actions_verified"]["checked_decisions"],
                         sum(r["n"] for r in rows))
        for history in ledger["histories"].values():
            for e in history:
                e["retained"]["gate"][0]=100
        self.assertEqual(m.attribute(scores,ledger)[0],rows)
        for k,v in estimates.items():
            x=result["judges"]["g5"]["selection"]
            y=result["judges"][k]["selection"] if k!="zero" else 0
            self.assertAlmostEqual(x-y,v["pp"])
        self.assertEqual(m.lineage_tables.encode(rows).count(b"\n"),7681)


if __name__=="__main__":
    unittest.main()
