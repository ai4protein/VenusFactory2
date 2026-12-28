from fractions import Fraction as F
from unittest import TestCase

from rounds import Program,START
from costs import accounting
from transitions import contrast, transition


class Components(TestCase):
    def test_symmetric_split(self):
        self.assertEqual(contrast(F(1),F(2),F(1),F(1))[4:],(0,F(1,2),-F(1,2),-1))

    def test_equal_journal_contribution(self):
        alt = Program({"mix":1,"gate":START.export()["gate"]})
        def fetch(program):
            base = ("retain",(0,1),1)
            return ([[base],[base]*5] if program==START else
                    [[("accept",(0,2),0)],[("accept",(0,2),2)]*5])
        result = transition(START,alt,fetch)
        self.assertEqual(result["means"]["change"],0)
        self.assertEqual(result["means"]["gate"],0)
        self.assertEqual(result["changed"],6)
        self.assertEqual(result["actions"]["retain-accept"]["net"],4)
        self.assertEqual(result["actions"]["retain-accept"]["contribution"],0)

    def test_contradiction(self):
        alt = Program({"mix":1,"gate":1})
        with self.assertRaises(ValueError):
            transition(START,alt,lambda p:[[("retain",(0,1),int(p==START))]])


class Meters(TestCase):
    def test_missing_is_not_zero(self):
        costs = dict(input_tokens=20,output_tokens=10,cached_input_tokens=5,
                     reasoning_output_tokens=1,total_tokens=30)
        rows = [dict(case=f"revision-{i}-{arm}-{g}",requested="gpt-6.3-astra",
                     effort="ultra",usage=costs.copy(),seconds=8,reconnections=1,
                     observed_model=False,observed_effort=False,status="valid",cost_usd=None)
                for arm in ("linked","reassigned","uninformed") for i in range(3)
                for g in range(1,5)]
        self.assertEqual(accounting(rows)["all"]["totals"]["total_tokens"],1080)
        rows[0]["usage"]["total_tokens"] = None
        rows[0]["status"]="failed_delivery"
        report = accounting(rows)
        self.assertIsNone(report["all"]["totals"]["total_tokens"])
        self.assertEqual(report["all"]["known"],1050)
        self.assertEqual(report["unsuccessful"]["missing"],1)
        with self.assertRaises(ValueError):
            accounting(rows[:-1])
        rows[0]["usage"]["total_tokens"]=9
        with self.assertRaises(ValueError):
            accounting(rows)
