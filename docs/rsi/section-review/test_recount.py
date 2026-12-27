from itertools import product
from unittest import TestCase
from copy import deepcopy
from pilot import score
from replay import describe, pick, PAIRS
from recount import decompose


def window(a,b,c):
    return score([(((a,100),),(1,)),(((b,100),(c,100)),(1,1))])


class Mirror(TestCase):
    def test_calculation(self):
        x=window(57,81,94)
        y=window(83,46,59)
        a,b=x["by_method"][1:3]
        self.assertEqual(a[0],2)
        self.assertEqual(b[0],1)
        self.assertEqual([a,b],y["by_method"][1:3][::-1])
        self.assertAlmostEqual(a[3],0.47943,places=5)
        self.assertAlmostEqual(b[3],0.43241,places=5)
        journals=[[x,y,x,x]]
        data=describe(journals,PAIRS[0],100)
        diffs=data["direct_minus_proxy"]
        self.assertEqual([diffs[k]["per100"] for k in ("1","2","3","23")],[-50,-50,50,0])
        self.assertEqual(data["actions"]["direct"]["rollback"],dict(benefit=1,harm=1,tie=0))
        self.assertEqual(data["journals"]["strict_rollback"],1)
        self.assertEqual(decompose(journals,data)["oppose"]["net"],-2)
    def test_tie(self):
        w=score([(((65,100),),(1,)),(((75,100),),(1,))])
        a,b=w["by_method"][1:3]
        self.assertEqual(a,b)
        for k in (1,0):
            self.assertEqual(pick([a,b],k,"proxy"),k)
    def test_multiset(self):
        choices=[window(57,81,94),window(83,46,59),window(10,70,80),
                 score([(((25,100),),(0,)),(((18,100),),(0,))])]
        journals=list(product(choices,repeat=4))
        for pair in PAIRS:
            v=describe(journals,pair,100)
            decompose(journals,v)
            for key in ("forced","actions"):
                bad=deepcopy(v)
                bad[key]["direct"]["rollback"]["harm"]+=1
                with self.assertRaises(ValueError):
                    decompose(journals,bad)
