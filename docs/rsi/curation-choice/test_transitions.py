import unittest

from transitions import partition,crossed,transitions,category,secondary
from test_trial import panel
from test_writer import fake
from episodes import pairs
from actions import decisions
from totals import evaluate


class Switches(unittest.TestCase):
    def test_exclusive_regret(self):
        t = [250000,200000,100000]
        self.assertEqual(category(0,t),"held")
        self.assertEqual(category(1,t),"outperformed_adopt")
        self.assertEqual(category(2,t),"optimal")
        self.assertEqual(category(2,[10,0,11]),"harmful_revert")
        report = partition([[t]],["0","1","2"])
        self.assertAlmostEqual(report["overall"],250/3,8)
        self.assertEqual(report["counts"]["best_revert"],1)
        self.assertEqual(report["counts"]["optimal"],1)

    def test_flow(self):
        old,new = ["000","100","222"],["010","212","201"]
        audits = [[[3000,1000,7000],[6000,0,500]],[[2000]*3]]
        moves = transitions(audits,old,new)
        self.assertEqual(moves["moves"],dict(unchanged=3,improved=2,harmed=2,tied=2))
        # Within the larger group the action gains are 0,-6,0 and 6,6,-5.5.
        self.assertAlmostEqual(moves["gain"],0.5/12,8)

    def test_interaction(self):
        t = [[[50000,20000,40000]]]
        v = crossed(t,[["0"]*3,["2"]*3,["1"]*3,["0"]*3])
        self.assertEqual(v,dict(losses=[50,40,20,50],program=10,memory=-10,overall=0,
                                program_old_bank=30,program_new_bank=-10))

    def test_programs(self):
        dev = [panel(6,i) for i in range(4)]
        groups = panel(3,91)
        pol = fake(dev)[0]
        s = [x for x,_ in pairs(groups)]
        choices = decisions(pol,dev,s)
        detail = secondary(groups,dev,pol,choices,evaluate("act",groups,choices))
        for row in detail["steps"]:
            self.assertEqual(sum(row["warm"]["moves"].values()),27)
            self.assertAlmostEqual(sum(row["warm"]["contributions"].values()),row["warm"]["gain"],7)
