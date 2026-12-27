"""Behavior hashes bind even when gains happen to cancel."""
from contextlib import redirect_stdout
import io
import unittest

import bank
import evaluation
from pilot import ac, wire
import stability


class Stability(unittest.TestCase):
    def test_reference_and_tampering(self):
        batch, _ = bank.load()
        programs = [wire(ac.parse(p)) for p in (ac.IDENTITY, ac.SIGNED)]
        report = dict(formulas=programs)
        with redirect_stdout(io.StringIO()):
            for key, i in (("first",40),("second",50)):
                data = batch(3,range(i,i+10))
                panels = {}
                for parent in ac.PARENTS:
                    panels[parent] = evaluation.measure(
                        parent, data, stability.histories(parent,batch), programs)
                report[key] = dict(scores=panels)
            answer = stability.verify(batch,report)
        counts = answer["counts"]
        self.assertEqual(counts["votes"], 3*2*2*2*10*560)
        self.assertEqual(counts["differences"],0)
        report["first"]["scores"]["original"]["0"]["linked"]["hash"] = "x"
        self.assertRaises(ValueError, stability.verify, batch, report)
