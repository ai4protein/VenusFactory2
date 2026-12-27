import unittest
from itertools import product
from test_gate import journal
import effects as e


class Aggregates(unittest.TestCase):
    def test_pointer(self):
        rows=[journal(q) for q in product((-1,0,1),repeat=3)]
        raw,_=e.performance(rows,[e.BASELINES["latest"]]*3)
        for group,value in zip(rows,raw,strict=True):
            points=0
            w0,w1,w2=group[0]
            for a in (0,1):
                b=1-a
                if w0[b][0]>w0[a][0]:
                    points+=w1[b][0]+w2[a if w1[a][0]>w1[b][0] else b][0]
                else:
                    points+=w1[a][0]+w2[a][0]
            self.assertEqual(points*9,value)

    def test_intervals(self):
        inp=[(0,24,0,48,0,72,0)+(0,)*len(e.BASELINES)]*4
        stats=e.inference(inp,[0,1,1,1],100)
        for k in ("linked_slope","g1_step","g2_step","g3_step"):
            self.assertAlmostEqual(stats[k]["per100"],100/3)
            self.assertAlmostEqual(stats[k]["ci"][0],100/3)
        self.assertAlmostEqual(stats["g3_vs_g0"]["per100"],100)
        self.assertEqual(stats["rotated_slope"]["per100"],0)
        self.assertIsNone(e.inference(inp,[0]*4,100)["g3_vs_g0"]["ci"])
        inp[-1]=(72,0,0,0,0,0,0)+(0,)*len(e.BASELINES)
        self.assertAlmostEqual(e.inference(inp,[1,1,1,2],200)["g3_vs_g0"]["per100"],50)

    def test_known(self):
        rows=[journal((1,1,1))]*25
        track={key:e.BASELINES["never"] for key in e.LABELS}
        track["g3_linked"]=e.BASELINES["latest"]
        report=e.report(rows,list(range(25)),[track]*3,[0,1,2],200)
        self.assertEqual(report["tables"]["g3_linked"]["per100"],100)
        self.assertEqual(report["tables"]["g0"]["per100"],75)
        self.assertTrue(report["joint"])
        self.assertEqual(report["contrasts"]["g3_vs_latest"]["ci"],[0,0])
        self.assertEqual(report["contrasts"]["g3_vs_never"]["per100"],25)
        for g in range(1,4):
            self.assertEqual(report["contrasts"][f"rotated_g{g}_step"]["per100"],0)
        self.assertIsNone(report["tables"]["never"]["actions"]["rollback"]["rate"])
        self.assertEqual(report["tables"]["latest"]["actions"]["retain"]["rate"],1)
        self.assertEqual(report["tables"]["latest"]["actions"]["install"]["rate"],.5)
        self.assertEqual(report["leave_out"]["g0"]["byline"],[25]*3)
        self.assertFalse(e.report(rows,list(range(25)),[track]*3,[0,1],200)["joint"])
        self.assertFalse(e.report(rows,[0]*25,[track]*3,[0,1,2],200)["joint"])
        self.assertIsNone(e.report([],[],[track]*3,[0,1,2],100))
