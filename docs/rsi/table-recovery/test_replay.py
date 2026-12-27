from itertools import product
from fractions import Fraction as Q
import unittest

import replay
from replay import pr,gate,independent


def example(s,t,u):
    return [[[[1,1,0],[1+z,0,1]] for z in (s,t,u)] for k in range(3)]


class Recheck(unittest.TestCase):
    def test_truth_table(self):
        rows=[example(*x) for x in product((-1,0,1),repeat=3)]
        first=gate.BASELINES["latest"]
        second=gate.BASELINES["proxy"]
        pair=replay.matched(rows,0,False,first,second)
        for mask in pr.COMBINATIONS:
            rules=(second[0] if mask.entry else first[0],second[1] if mask.keep else first[1])
            expected=independent.simulate(rows,[rules]*3)[0]
            ref=independent.simulate(rows,[gate.BASELINES["never"]]*3)[0]
            score,forced=zip(*(v.evaluate(mask) for v in pair.cases))
            self.assertEqual(sum(score)*12,expected["raw"]-ref["raw"])
            # Never-install uses a forced keep. Its summed forced baseline
            # equals always-restore only because both orientations are present.
            self.assertEqual(sum(forced)*6,expected["forced"]-ref["forced"])

    def test_nonanticipation(self):
        rows=[example(*x) for x in product((-1,0,1),repeat=3)]
        a=gate.BASELINES["latest"]
        b=gate.BASELINES["never"]
        v=replay.matched(rows,1,False,a,b)
        w=replay.matched(rows,1,True,a,b)
        self.assertTrue(any(x.trial!=y.trial for x,y in zip(v.cases,w.cases)))
        for l,r in zip(v.cases,w.cases,strict=True):
            self.assertEqual((l.current,l.proposed,l.key),(r.current,r.proposed,r.key))
        seq={"g0":a,"g1_linked":b,"g2_linked":a,"g3_linked":b}
        for method in replay.METHODS:
            x=replay.trajectory(method,[rows,rows,rows],seq,"linked")
            y=replay.trajectory(method,[rows,rows,list(reversed(rows))],seq,"linked")
            self.assertEqual(x[0][:3],y[0][:3])

    def test_control_pairing(self):
        rows=[example(1,0,-1),example(1,-1,1),example(-1,1,1)]
        a=gate.BASELINES["always"]
        b=gate.BASELINES["never"]
        block=replay.matched(rows,2,True,a,b)
        self.assertEqual((block.cases[0].trial,block.cases[0].audit),(Q(-1,2),Q(1,2)))
        self.assertTrue(block.cases[0].current.keep)
        self.assertTrue(block.cases[0].proposed.keep)
