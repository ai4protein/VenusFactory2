"""Counterexamples for a fixed policy with a changing amount of information."""
import unittest
from unittest.mock import patch

import learning
from test_panels import example


class HistorySizeTests(unittest.TestCase):
    def test_paired_bootstraps_and_clusters(self):
        x = [0,0,0.01,0.01]
        outcome = learning.bounds([x,x,[-1,-1,-1,-1]],[2,2],100)
        self.assertEqual(outcome,[[50]*3,[50]*3,[-10000]*3])
        y = learning.bounds([x,x],[4],100)
        self.assertEqual(y[0],y[1])
        self.assertLess(y[0][1],y[0][2])

    def test_prefix_winner_excludes_future_rows(self):
        panel = example(9)
        wave = panel["waves"][0]
        indices = learning.static(wave,panel["prior"],0,2)
        for journal in wave[2:]:
            journal[0][1][-4:] = [0]*4
        other = learning.static(wave,panel["prior"],0,2)
        self.assertEqual(other[:2],indices[:2])
        self.assertNotEqual(other[2],indices[2])

    def test_small_and_large_support(self):
        self.assertEqual(learning.study(example(3)),{"status":"insufficient"})
        fn = learning.bounds
        with patch.object(learning,"bounds",side_effect=lambda x,n:fn(x,n,100)):
            report = learning.study(example(8))
        self.assertEqual(report["sizes"],[[n]*4 for n in (2,2,3,4)])
        self.assertEqual(report["targets"],[4]*4)
        from account_changes import fixed
        panel = example(8)
        accounting = fixed(panel,learning.paired(panel),report)
        self.assertEqual(set(accounting),set(learning.METHODS))
        self.assertEqual(accounting["presence"][1]["F"],0)
        self.assertEqual(accounting["ridge"][0]["linked"]["pairs"],6*16)
        for result in report["results"]:
            self.assertEqual(result["intervals"]["presence_F"],[0,0,0])
            for curve in result["curves"].values():
                self.assertEqual(curve[0],curve[1])
            for step in result["fixed"]:
                self.assertEqual(len(step["values"]),6)
                self.assertEqual(len(step["choices"]),4)
