import unittest
from fractions import Fraction as Q

import diagnostics as d
import gate
import loop
from exposure import Outcome
from test_loop import ONE, NONE, W, fake


class Diagnostic(unittest.TestCase):
    def test_censored(self):
        rows = tuple(Outcome(False,a,k,Q(3),Q(3)) for a,k in
                    ((False,False),(False,True),(True,False),(True,True)))
        a,b = d.memories(rows,"executed")
        self.assertEqual(a,rows[2:])
        self.assertEqual(b,rows[3:])
        self.assertEqual(d.memories(rows,"missed"),(a,a))
        self.assertEqual(d.memories(rows,"premature"),(rows[:2]+b,)*2)
        self.assertEqual(d.memories(rows,"cold"),((),()))

    def test_full_cold(self):
        unit = ((Q(-1),Q(-1),Q(6),Q(2)),)*4
        e = (unit,)*5
        record = d.checkpoint(gate.START,e)
        self.assertEqual(record["values"]["full"],"4")
        self.assertEqual(record["values"]["executed"],"0")
        self.assertEqual(record["effects"]["cold"]["help"],16)
        self.assertEqual(record["effects"]["reassigned"]["gain"],"0")

    def test_interventions_never_replace_actual_scores(self):
        episode = loop.data()[2]
        for rule in (ONE,NONE,W,gate.FIXED):
            record = d.checkpoint(rule,episode)
            self.assertEqual(len(set(record["values"].values())),1)

    def test_single_failed_proposal(self):
        def simulate(questions):
            result = fake(questions)
            if "g3-s0-linked" in result:
                result["g3-s0-linked"].update(program=None,error="invalid_program")
            return result
        report = loop.run(loop.data(),simulate)
        summary = d.summarize(report)
        part = summary["arms"]["linked"]
        self.assertEqual(part["actions"]["F"],1)
        self.assertEqual(len(part["delayed"]["actions"]),14)
        self.assertEqual(sum(part["comparisons"]["fixed"]["transitions"].values()),14)
        self.assertEqual(part["scheduled"],15)
        report["paths"]["1-linked"]["readout"][1]["value"] = "100000000000"
        with self.assertRaises(ValueError):
            d.summarize(report)
