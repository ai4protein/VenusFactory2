"""Do not fetch samples or contact a writer."""
from fractions import Fraction as Q
from random import Random
from unittest import TestCase, main

import scoring as s


class Analysis(TestCase):
    def test_fixed_candidate_scores_and_pooled_unit(self):
        rng = Random(624)
        groups = []
        for _ in range(20):
            data = tuple(tuple(rng.randrange(4) for _ in range(4)) for j in range(12))
            groups.append((data[:6], data[6:]))
        h,t = groups[0]
        def brier(p,z):
            return p*p+(1-2*p)*Q(z,3)
        for mode in ("recent","shrink"):
            ref = s.baselines(h,t,mode)
            self.assertEqual(ref["pooled"],s.UNIT*sum(brier(Q(x+y+v+1,11),z) for x,y,v,z in t))
            self.assertEqual(ref["always"],s.UNIT*sum(brier(Q(x+1,5),z) for x,_,_,z in t))
            self.assertEqual(ref["screen"],s.total(s.scores(s.DEFAULT,h,t,mode)))
        self.assertEqual(len(list(s.transform(h))),32)

    def test_identical_policies_with_a_deliberately_bad_cold_branch(self):
        rng = Random(682)
        data = tuple(tuple(rng.randrange(4) for _ in range(4)) for j in range(12))
        h,t = data[:6],data[6:]
        example = s.Program(dict(offer="r",restore=["ifpos","n","d",["sub",0,"d"]]))
        intact = s.total(s.scores(example,h,t,"recent"))
        self.assertEqual(s.distort(example,(h,t)),(32*intact,0,0))
        all_same = {(arm,i,g):example for arm in s.ARMS for i in range(3) for g in range(5)}
        report = s.analyze(all_same,[(h,t)]*20,"recent")
        self.assertFalse(report["passed"])
        self.assertEqual(report["contrasts"]["content"]["gain"],0)
        self.assertEqual(report["contrasts"]["learning_since_0"]["interval"],[0,0])
        self.assertFalse(any(report["forecast_disagreements"].values()))

    def test_contrast_order_and_scaling(self):
        rows = [[6*s.UNIT*j]*20 for j in (0,1,2)]
        a = s.effect(rows)
        self.assertEqual(a["gain"],1000)
        self.assertEqual(a["interval"],[1000,1000])
        self.assertEqual(a["drop"],[1000,1000])
        self.assertEqual(a["writers"],[0,1000,2000])
        self.assertEqual(s.effect(rows,32)["gain"],31.25)


if __name__=="__main__":
    main()
