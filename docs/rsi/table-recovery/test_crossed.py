from unittest import TestCase

import crossed
from replay import gate, independent, matched, pr
from test_replay import example


class Crossing(TestCase):
    def test_source_and_index(self):
        old = {k:("a",k) for k in independent.LABELS}
        for a in crossed.ARMS:
            for b in crossed.ARMS:
                new = crossed.combine_reference(a,b,old)
                self.assertEqual(new["g0"],old["g0"])
                self.assertEqual(len(new),4)
                for t in range(1,4):
                    self.assertEqual(new[f"g{t}_{b}"],old[f"g{t}_{a}"])

    def test_forced_direction_not_just_total(self):
        group = [example(1,-1,1)]
        keep = gate.BASELINES["never"]
        back = gate.policy("+00ooo","+01ooo")
        batch = matched(group,1,False,keep,back)
        for i,case in enumerate(batch.cases):
            self.assertTrue(case.current.keep)
            self.assertFalse(case.proposed.keep)
            self.assertEqual(case.evaluate(pr.UNCHANGED)[1]*2, 1 if i%2==0 else -1)
            self.assertEqual(case.evaluate(pr.RETENTION)[1],0)
            self.assertEqual(case.evaluate(pr.UNCHANGED)[0],0)
