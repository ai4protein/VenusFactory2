"""Projection invariance against future outcomes and comparisons to reference losses."""
from copy import deepcopy
from random import Random
import unittest

from menu import AUDIT, SHRUNK, U, DEN, truncate, close, encode, decode, menus, policies, root
from panels import make, evaluate, pack
import json


def example(n=3):
    rng=Random(47395)
    def journal():
        return [[[rng.randrange(1000001) for _ in range(20)],
                 [rng.randrange(2) for _ in range(20)]] for k in range(2)]
    return dict(prior=[540000,120000],support=[journal() for _ in range(n)],
                waves=[[journal() for _ in range(n)] for _ in range(4)])


class Programs(unittest.TestCase):
    def test_holdout_and_separation(self):
        self.assertEqual((len(menus()),len(menus(True))),(18,9))
        self.assertFalse(set(menus())&set(menus(True)))
        self.assertTrue(all(len(set(m))==3 for m in menus()+menus(True)))

    def test_unseen_outcomes(self):
        data=example()
        prior=data["prior"]
        main,other=data["waves"][0][:2]
        selected=menus()[:3]
        fit=policies(data,dict.fromkeys(v for group in selected for v in group))
        original,shifted=close(main,other,prior,fit,selected)
        changed=deepcopy(main)
        for endpoint in changed:
            endpoint[1][16:]=[1-y for y in endpoint[1][16:]]
        result,reassigned=close(changed,other,prior,fit,selected)
        self.assertEqual(shifted,reassigned)
        self.assertNotEqual(original,result)
        for a,b,c in zip(original,result,reassigned,strict=True):
            self.assertEqual(a.features,b.features)
            self.assertEqual(a.features,c.features)
        for source,expected in ((main,original),(other,shifted)):
            def audit(row,donor):
                return make(truncate(row,16),truncate(donor,16),prior,True)
            target=[audit(main,source)]
            support=[make(truncate(row,12),truncate(row,12),prior,True) for row in data["support"]]
            for v,j in zip(selected,expected,strict=True):
                for policy,score in zip(v,j.losses,strict=True):
                    mean=sum(r[4] for r in evaluate(policy,support,target)[0])/12
                    self.assertAlmostEqual(score/DEN,mean,places=13)
        wave=tuple(((original*6,),(shifted*6,)))
        self.assertEqual(decode(json.loads(pack(encode([wave]*4)))),[wave]*4)

    def test_scaling(self):
        self.assertEqual(root(25,4),2)
        self.assertEqual(root(49,4),4)
        self.assertEqual(root(0,U),0)
        for value in (-1,0,1):
            x=(value,value,1,1,0,0,0,0,0,0)
            self.assertEqual(AUDIT.choose(x),int(value>0))
            self.assertEqual(SHRUNK.choose(x),0)
