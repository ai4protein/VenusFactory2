import json
from itertools import product
from random import Random
import unittest
import compare as r

def flag(i):
    return dict(component=i,strict=True,balanced=False)


class Inference(unittest.TestCase):
    def test_initial_equivalence(self):
        policies=r.frozen()
        for u,p in product(range(-2,3),(-1,0,1)):
            data=dict(u=u,c=u,p=p,l=p,t=int(u==0),o=1)
            old,new=(r.s.choose(policies[k],data) for k in ("g0","g3_linked"))
            if u==p==0:
                self.assertEqual((old,new),(0,1))
            else:
                self.assertEqual(old,new)

    def test_smallest_proxy_difference(self):
        from pilot import score
        a=score([(((70,100),),(1,))]*2)
        a["by_method"][1][3]=1.0
        a["by_method"][2][3]=1.0+1e-12
        p=r.analyze([[a]*4],[flag(0)],100)
        self.assertEqual(p["mechanism"]["loss_breaks_tie"]["pairs"],3)
        self.assertEqual(p["mechanism"]["loss_breaks_tie"]["switches"],6)

    def test_components(self):
        for f in [[flag(1)],[flag(False)],[flag(0),flag(2)]]:
            with self.assertRaises(ValueError):
                r.check_flags(f)
        self.assertEqual(r.check_flags([flag(0),flag(1),flag(0)]),{0:2,1:1})

    def test_paired(self):
        a=[0,0,4,0]
        b=[0,0,-4,0]
        out=r.comparative([a,a,b],[1,1,2],1000)
        self.assertEqual(out["2"]["ci"],[-100,100])
        self.assertEqual(out["2"]["wins"],2)
        self.assertEqual(out["123"]["delta"],2)
        self.assertAlmostEqual(out["2"]["per100"],100/3)
        self.assertEqual(out["1"]["ties"],3)
        self.assertIsNone(r.comparative([a],[0],100)["23"]["ci"])
        self.assertEqual(out,r.comparative([a,a,b],[0,0,1],1000))

    def test_generated(self):
        rng=Random(77)
        from pilot import score
        panels=[]
        for i in range(31):
            panels.append([score([(((rng.randrange(1,100),100),),(rng.randrange(2),)) for _ in (0,1)])
                           for _ in range(4)])
        result=r.analyze(panels,list(map(flag,range(31))),100)
        self.assertTrue(result["adequate"])
        for name,stats in result["rules"].items():
            self.assertEqual(stats["correct"],sum(stats["windows"]),name)
            self.assertEqual(stats["actions"]["all"]["n"],186)
            self.assertEqual(stats["forced"]["all"]["n"],62)
        self.assertFalse(r.analyze(panels,[flag(0)]*31,100)["adequate"])
        self.assertIsNone(r.analyze([],[],100))

    def test_known_development_scores(self):
        panels=json.loads((r.LIB/"panels-54010941767b.json").read_bytes())["values"]
        Random(27831).shuffle(panels)
        result=r.analyze(panels[-35:],list(map(flag,range(35))),100)
        self.assertEqual(result["mechanism"]["loss_breaks_tie"]["net"],-18)
        self.assertEqual(result["rules"]["g2_linked"]["correct"],180)
        self.assertEqual(result["rules"]["g3_linked"]["correct"],171)
        self.assertEqual(result["g3_minus"]["g0"]["123"]["delta"],-5)
        self.assertEqual(result["g3_minus"]["g3_rotated"]["123"]["delta"],-3)
        self.assertFalse(result["joint"])
