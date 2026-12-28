from fractions import Fraction as F
from itertools import product
from random import Random
from unittest import TestCase, main
import frame


class Protocol(TestCase):
    def test_all_forecasts(self):
        def loss(p,k):
            return p*p+(1-2*p)*F(k,3)
        for x,y,t,z in product(range(4),repeat=4):
            old,current,offer = F(x+1,5),F(x+y+1,8),F(y+1,5)
            b = min([current,offer],key=lambda p:loss(p,t))
            vote,gain = frame.diagnostic([x,y,t,z])
            self.assertEqual(vote,loss(b,t)>loss(old,t))
            self.assertEqual(gain,43200*(loss(b,z)-loss(old,z)))

    def test_ineligible_or_uninformative(self):
        for n in (719,720):
            plan,dev,held = frame.allocation([[[0]*4,[0]*4]]*n)
            self.assertEqual(plan["capacity"],n==720)
            self.assertFalse(dev or held)

    def test_separate_roles(self):
        rng = Random(17)
        rows = [[[rng.randrange(4) for j in range(4)] for k in range(2)]
                for i in range(812)]
        plan,dev,held = frame.allocation(rows)
        self.assertTrue(plan["opportunity"]["advance"])
        self.assertEqual(plan["groups"],23)
        self.assertEqual(plan["remainder"],20)
        for i,d in enumerate(dev):
            self.assertEqual(d["train"]+d["approval"],[r[0] for r in rows[i*60:i*60+60]])
        for j,k in enumerate(("title","access")):
            for i,g in enumerate(held[k]):
                a = 240+24*i+12*j
                self.assertEqual(g,[r[j] for r in rows[a:a+12]])


if __name__=="__main__":
    main()
