"""Full numerical checks on fictitious observations. No provider calls or article access."""
from copy import deepcopy
from fractions import Fraction
from unittest import TestCase

import numpy as np

import action_changes
import artificial_table
import crossed_intervals as ci
import estimands
import evidence_tests as evidence
import monthly
import recompute_intervals as second
import terminal_cost
import verify_cost


def step(p,q=None,r=None,choice=0):
    return [[0,1 if q else None,2 if r else None],0,[0,0],choice,
            [[k] if k else None for k in (p,q,r)]]


class Cost(TestCase):
    def test_branches(self):
        for a,b,c in ((35,15,16),(35,None,15),(200,200,None),(120,None,None),(950,980,950)):
            for selected,value in enumerate((a,b,c)):
                if value is None:
                    continue
                row = step(a,b,c,selected)
                for y in (0,1):
                    actual,facts = terminal_cost.action(row,y)
                    check,estimate = verify_cost.consequence(row,y)
                    self.assertEqual((facts,actual),(check,estimate))

    def test_overlap_and_threshold(self):
        events = terminal_cost.action(step(35,15,14),0)[1]
        self.assertEqual(events["wrong_keep"],1)
        self.assertEqual(events["miss_install"]+events["miss_return"],2)
        self.assertEqual(events["cost_wrong_keep"],35**2-14**2)
        self.assertEqual(terminal_cost.action(step(34,15),0)[1]["miss_install"],0)
        self.assertEqual(terminal_cost.action(step(35,15),0)[1]["miss_install"],1)
        self.assertEqual(terminal_cost.action(step(15,35,None,1),0)[1]["harm_install"],1)
        self.assertEqual(terminal_cost.action(step(15,14,35,2),0)[1]["harm_return"],1)
        self.assertRaises(ValueError,terminal_cost.action,step(20,None,None,1),0)

    def test_switch_sign(self):
        left,right = step(400,600),step(400,600,None,1)
        self.assertEqual(action_changes.difference(left,right,1,True),(0,1,1,200000))
        self.assertEqual(action_changes.difference(left,right,0,True),(0,1,1,-200000))
        self.assertRaises(ValueError,action_changes.difference,left,step(400,700),0,True)

    def test_thresholds(self):
        t = next(row for row in estimands.targets() if row.name == "A.G5-G1")
        self.assertTrue(ci.interpret(t,Fraction(1,500),[0.001,0.01]))
        self.assertFalse(ci.interpret(t,Fraction(1,501),[0.001,0.01]))
        self.assertFalse(ci.interpret(t,Fraction(1,500),[0,0.01]))
        preserve = next(row for row in estimands.targets() if row.name == "C.G5-G1")
        self.assertFalse(ci.interpret(preserve,0,[-0.002,0.01]))
        self.assertTrue(ci.interpret(preserve,0,[-0.001999,0.01]))

    def test_history_resolution(self):
        for g in (1,2,3):
            self.assertEqual(monthly.item(9,"paired",g),monthly.item(9,"swapped",g))
        self.assertNotEqual(monthly.item(9,"paired",4),monthly.item(9,"swapped",4))
        self.assertEqual(len(monthly.histories()),181)
        self.assertEqual(len(set(terminal_cost.FIELDS)),len(terminal_cost.FIELDS))


class Resampling(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sample,cls.labels,cls.months,cls.skip,cls.sizes,cls.raw = artificial_table.archive()
        cls.panels = monthly.parse(cls.raw)
        cls.complete = monthly.total(cls.panels[str(i)] for i in range(22))
        cls.draws = 163
        cls.main,cls.sensitivity = ci.evaluate(cls.panels,draws=cls.draws)

    def test_replicated_indexing(self):
        result = second.verify(self.panels,self.main,self.sensitivity,draws=self.draws)
        self.assertEqual(result,dict(contrasts=103,sensitivity=18,draws=self.draws))
        self.assertGreater(len({k["point"] for k in self.main.values()}),5)

    def test_sensitivity_rejected(self):
        altered = deepcopy(self.sensitivity)
        altered["E.G5-G3"]["months"][2] += 0.0001
        self.assertRaises(ValueError,second.verify,self.panels,self.main,altered,draws=self.draws)
        changed = deepcopy(self.main)
        changed["order.J.G4"]["confidence"] = 95
        self.assertRaises(ValueError,second.verify,self.panels,changed,self.sensitivity,draws=self.draws)

    def test_inconsistent_csv(self):
        self.assertRaises(ValueError,monthly.parse,self.raw+self.raw.splitlines()[-1]+b"\n")
        self.assertRaises(ValueError,monthly.parse,self.raw.replace(b"0,fixed,",b"1,fixed,",1))
        changed = deepcopy(self.panels["0"])
        changed["edition33-00-paired-5"]["J_regret"] += 1
        self.assertRaises(ValueError,verify_cost.totals,changed)

    def test_unequal_sizes(self):
        self.assertGreater(max(self.sizes),min(self.sizes))
        q = self.main["J.G5-G3"]
        total = sum(self.complete[monthly.item(b,"paired",3)]["J"]-
                    self.complete[monthly.item(b,"paired",5)]["J"] for b in range(12))
        self.assertEqual(q["point"],total/(2760*1_000_000))
        self.assertAlmostEqual(q["point"],sum(self.main["J.G5-G3."+v]["point"]
                                               for v in ("choice","credit")),places=13)
        self.assertEqual(self.sensitivity["J.G5-G3"]["retained"],230-sum(self.skip))

    def test_block_counts(self):
        writers,months = ci.plans(125,False)
        self.assertTrue(np.array_equal(writers.sum(axis=1),np.full(125,12)))
        self.assertTrue(np.array_equal(months.sum(axis=1),np.full(125,22)))
        several = np.array([[2,2,0,1],[0,0,0,1]])
        self.assertEqual(ci.counts(several,4).tolist(),[[1,1,2,0],[3,1,0,0]])

    def test_repeated_initial_author(self):
        result = evidence.performance(self.complete)
        self.assertEqual(result["swapped.G3"],result["paired.G3"])
        self.assertEqual(result["displaced.G1"],result["withheld.G1"])
        self.assertEqual(result["displaced.G1"]["J"]["pairs"],2760)
        self.assertEqual(result["paired.G1"]["E"]["counts"]["install"],0)
        self.assertIsNone(result["paired.G1"]["E"]["errors"]["harm_return"]["conditional"])

    def test_logic(self):
        result = evidence.conclusion(self.complete,self.main)
        self.assertEqual([result["families"][f]["required"] for f in
                          ("learning","decisions","procedure","credit","order")],[20,10,16,2,2])
        altered = deepcopy(self.main)
        for item in altered.values():
            if item["passed"] is not None:
                item["passed"] = True
        for gen in (4,5):
            altered[f"order.J.G{gen}"]["point"] = 0.003*(-1)**gen
        self.assertFalse(evidence.groups(altered)["order"]["supported"])
        altered["A.G5-G1"]["passed"] = False
        self.assertFalse(evidence.conclusion(self.complete,altered)["joint"])

    def test_errors(self):
        events = deepcopy(self.main)
        for k in terminal_cost.EVENTS:
            events[k+".rate"]["interval"] = [0.02,0.05]
            events[k+".cost"]["interval"] = [0.01,0.02]
        enough = dict.fromkeys(terminal_cost.DIRECTIONS,20)
        self.assertTrue(evidence.error_evidence(events,enough)["harm_install"]["supported"])
        events["miss_install.cost"]["interval"][0] = -0.002
        self.assertFalse(evidence.error_evidence(events,enough)["harm_install"]["supported"])
        enough["better_return"] = 19
        self.assertFalse(evidence.error_evidence(events,enough)["miss_return"]["supported"])

    def test_transitions(self):
        table = action_changes.Switches()
        for i,y in enumerate(self.labels):
            table.accumulate(self.sample[i%4]["programs"],y)
        result = table.audit(self.complete)
        self.assertEqual(result["pairs"],2760)
        self.assertEqual(len(result["changes"]),27)
        self.assertEqual(result["versions"]["paired.G1"],[[2760]])
        result["changes"]["paired.G5-G3"][0][0]["gain"] += 1
        self.assertRaises(ValueError,table.audit,self.complete)
