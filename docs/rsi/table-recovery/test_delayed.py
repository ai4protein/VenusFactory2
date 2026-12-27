from unittest import TestCase
import delayed
from replay import gate
from test_replay import example


class Timing(TestCase):
    def test_hold_third(self):
        writer={"g0":gate.BASELINES["never"],"g1_linked":gate.BASELINES["latest"],
                "g2_linked":gate.BASELINES["always"]}
        rows=[example(1,1,-1)]
        for k in delayed.POLICIES:
            a=delayed.delayed(k,[rows]*3,writer,"linked")
            b=delayed.delayed(k,[rows,rows,[example(1,-1,1)]],writer,"linked")
            self.assertEqual(a[0][:2],b[0][:2])
            if not k.endswith("later"):
                self.assertEqual(a,b)
        with self.assertRaises(ValueError):
            delayed.delayed("split_later",[rows]*2,writer,"linked")

    def test_later_evidence_can_reverse_verdict(self):
        writer={"g0":gate.BASELINES["never"],"g1_linked":gate.BASELINES["latest"],
                "g2_linked":gate.BASELINES["never"]}
        train=[[example(1,1,1)],[example(1,-1,-1)],[example(1,1,1)]]
        same,_=delayed.delayed("split_same",train,writer,"linked")
        after,_=delayed.delayed("split_later",train,writer,"linked")
        self.assertNotEqual(same[0],same[1])
        self.assertEqual(after[0],after[1])
