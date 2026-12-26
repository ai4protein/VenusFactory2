"""Small known answers for the optional development-only proposal operator."""
from copy import deepcopy
from random import Random
import unittest
from scripts.evidence_lab import evaluate_lineage_repair as driver

model=driver.repair
initial=driver.run.INITIAL


def event(case):
    return dict(scores=[dict(saving=v) for v in case],error=None,
                before=initial,proposal=dict(initial,generate=[0,1,0,0,0,0,0,0]),
                gate=initial["gate"],retained=initial,action=driver.run.policy.gate(initial["gate"],*case[:2]))


class TestRepair(unittest.TestCase):
    def test_no_gain(self):
        baseline=[0,50,0]
        tie=([0]*16,[0]*16,[0]*16)
        for i in range(4):
            self.assertEqual(model.propose(baseline,[tie]*i),baseline)
        with self.assertRaises(ValueError):
            model.propose(baseline,[tie]*4)
        with self.assertRaises(ValueError):
            model.propose([True,0,0],[])

    def test_false_rejection(self):
        gate=[0,50,0]
        case=([1,-1]*8,[1]*16,[1]*16)
        self.assertEqual(model.propose(gate,[case]),gate)
        self.assertEqual(model.propose(gate,[case]*2),[-1,50,0])

    def test_inappropriate_withdrawal(self):
        case=([1]*16,[-1]*16,[2]*16)
        self.assertEqual(model.propose([0,50,0],[case]*2),[0,51,0])

    def test_bad_acceptance(self):
        case=([1]*16,[-1]*16,[-2]*16)
        self.assertEqual(model.propose([0,51,0],[case]*2),[0,50,0])

    def test_tradeoff(self):
        trap=([1]*16,[-1]*16,[-1]*16)
        better=([1]*16,[-1]*16,[10]*16)
        self.assertEqual(model.propose([0,50,0],[trap,better]),[0,50,0])

    def test_exact(self):
        r=Random(33)
        for _ in range(12):
            cases=[tuple([r.randrange(-100,101) for _ in range(16)] for k in range(3))
                   for i in range(3)]
            gate=[r.randint(-100,100),r.randint(0,100),r.randint(-100,100)]
            before=deepcopy(cases)
            proposal=model.propose(gate,cases)
            self.assertEqual(proposal,driver.independent.propose(gate,cases))
            self.assertEqual(cases,before)
            self.assertTrue(all(model.earnings(proposal,c)>=model.earnings(gate,c) for c in cases))

    def test_future(self):
        case=([1]*16,[-1]*16,[2]*16)
        history=[event(case) for _ in range(5)]
        old=driver.projected(1,history,4)
        history[3]["scores"][2]["saving"]=[-720000]*16
        new=driver.projected(1,history,4)
        self.assertEqual(old[2]["v"],new[2]["v"])
        self.assertEqual(old[2]["w"],new[2]["w"])
        self.assertEqual(new[2]["action"],"A")
        self.assertEqual(new[2]["saving_pp"],-1)
        self.assertEqual(new[2]["changed_inheritance"],1)
        history[2]["error"]="timeout"
        self.assertEqual(driver.projected(1,history,4)[2]["changed_gate"],0)

    def test_missing(self):
        tie=([0]*16,[0]*16,[0]*16)
        history=[dict(event(tie),error="timeout",action="failed",proposal=None) for _ in range(5)]
        rows=[v for p in range(1,13) for g in (4,5) for v in driver.projected(p,history,g)]
        summary=driver.summarize(rows)
        self.assertEqual(summary["5"]["matched"]["branches"]["failed"]["n"],12)
        self.assertEqual(summary["4"]["rotated"]["savings_pp"],0)
        self.assertEqual(driver.tables.encode(rows).count(b"\n"),97)


if __name__=="__main__":
    unittest.main()
