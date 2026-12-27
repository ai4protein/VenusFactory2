from itertools import product
from unittest import TestCase
import math
from pilot import score
import replay as r


def columns(g):
    a,b=(2,1) if g>0 else (1,2) if g<0 else (1,1)
    return ([a,0,0,a/2],[b,0,0,b/2])


class Decisions(TestCase):
    def test_all_signs(self):
        for diffs in product((-1,0,1),repeat=4):
            p=[columns(d) for d in diffs]
            for rule in r.RULES:
                installed=0
                for t,act,hits,margin,choice in r.path(p,rule):
                    d=diffs[t-1]
                    if rule=="proxy":
                        d=-d
                    if rule=="stay":
                        d=1
                    if rule=="switch":
                        d=-1
                    expected=installed if not d else int(d<0)
                    self.assertEqual(choice,expected)
                    self.assertEqual(act,["reject","install","rollback","retain"][2*installed+choice])
                    self.assertEqual(hits,p[t][choice][0])
                    self.assertEqual(margin,diffs[t]*(1-2*choice))
                    installed=expected

    def test_forced(self):
        for diffs in product((-1,0,1),repeat=4):
            p=[columns(d) for d in diffs]
            self.assertEqual(len(r.path(p,"direct",True)),1)
            t,name,hits,margin,k=r.path(p,"direct",True)[0]
            self.assertEqual((t,k),(2,int(diffs[1]<=0)))
            self.assertEqual(name,"retain" if k else "rollback")
            self.assertEqual(margin,diffs[2]*(1-2*k))

    def test_no_lookahead(self):
        panels=[columns(v) for v in (-1,0,1,1)]
        for rule in r.RULES:
            for t in range(1,4):
                other=panels[:t]+[columns(-1)]*(4-t)
                self.assertEqual([v[-1] for v in r.path(panels,rule)][:t],
                                 [v[-1] for v in r.path(other,rule)][:t])
    def test_errors(self):
        with self.assertRaises(ValueError):r.pick(columns(0),-1,"direct")
        with self.assertRaises(ValueError):r.pick(columns(0),0,"typo")
        bad=score([(((67,100),),(1,))]*2)
        r.validate(bad)
        bad["by_method"][0][-1]=math.nan
        with self.assertRaises(ValueError):r.validate(bad)
        bad=score([(((67,100),),(1,))]*2)
        bad["disagree"][2]=0
        with self.assertRaises(ValueError):r.validate(bad)

    def test_intervals(self):
        x=r.intervals([[0,1,-2,4]]*5,100)
        for k,v in zip(("1","2","3","23","123"),(25,-50,100,25,25)):
            for name in ("per100","lo","hi"):
                self.assertAlmostEqual(x[k][name],v)
        sample=[[0,2,1,0],[0,-2,-1,0]]
        x=r.intervals(sample,1000)
        self.assertEqual(x,r.intervals(sample,1000))
        self.assertEqual(x["23"],dict(per100=0,lo=-12.5,hi=12.5))

    def test_trajectory(self):
        a=score([(((46,100),),(1,))]*2)
        b=score([(((86,100),),(1,))]*2)
        for w in (a,b):
            r.validate(w)
        v=r.describe([[a,b,a,b]]*30,(0,2),100)
        self.assertEqual(v["oracle"],180)
        self.assertEqual(v["journal_fixed_oracle"],120)
        self.assertEqual(v["fixed"],[60,120])
        self.assertEqual(v["success_by_window"]["direct"],[0,0,0])
        self.assertTrue(v["support"])
        self.assertEqual(v["journals"],dict(first=30,second=30,both=30,strict_rollback=30))
        self.assertEqual(v["actions"]["direct"]["rollback"]["harm"],60)
        self.assertEqual(v["forced"]["direct"]["rollback"]["harm"],30)
        self.assertFalse(r.describe([[a,b,b,b]]*30,(0,2),100)["support"])
        self.assertFalse(r.describe([[a,b,a,b]]*19,(0,2),100)["support"])

    def test_all_empty(self):
        a=score([(((1,100),),(0,))]*2)
        s=r.methods([[a]*4])
        self.assertIsNone(s["choices"]["65"]["nonempty_rate"])
        self.assertEqual(s["choices"]["0"]["accuracy"],1)
        d=r.describe([[a]*4],(1,2),100)
        self.assertEqual(d["actions"]["direct"]["reject"]["tie"],6)
        self.assertEqual(d["forced"]["proxy"]["retain"]["tie"],2)
        self.assertFalse(d["support"])

    def test_orientation(self):
        for masks in product((0,1),repeat=4):
            windows=[score([(((x,100),),(y,)) for x in (60,90)]) for y in masks]
            for w in windows:r.validate(w)
            for rule in r.RULES:
                self.assertEqual(r.review(windows,(0,1),rule),r.review(windows,(1,0),rule))
