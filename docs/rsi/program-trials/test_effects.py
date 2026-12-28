"""Synthetic cross-checks for report units and assignment denominators."""
from fractions import Fraction as Q
import unittest
from unittest.mock import patch
import effects
from test_experiment import invented


class Measures(unittest.TestCase):
    def test_once_per_block(self):
        paired = effects.Paired()
        for b in range(13):
            for line in range(3):
                for _ in range(2):
                    paired.add("case",b,line,(Q(b==1),Q(line)))
        self.assertEqual(paired.means("case"), (Q(1,13),1))
        row = paired.intervals()["case"]
        self.assertEqual(row["terminal"]["lines"], [0,1,2])
        self.assertEqual(row["terminal"]["interval"], [1,1])
        self.assertEqual(row["value"]["interval"], [0,3/13])

    def test_synthetic_report(self):
        _, donors, rows = invented()
        fixed = [[[[1,2,2] for _ in range(4)] for _ in range(13)] for _ in range(7)]
        meta = dict(donors=donors,direct=fixed,budget={})
        result = effects.report(meta, rows)
        self.assertFalse(result["advance"])
        table = result["estimates"]
        self.assertEqual(table["fixed.6"]["value"]["mean"], 5/3)
        self.assertEqual(table["fixed.6"]["terminal"]["mean"], 2)
        for name in effects.NAMES:
            h = result["assigned"][name]
            self.assertEqual(h["assigned"],dict(rows=78,blocks=13))
            self.assertEqual(sum(h[k]["rows"] for k in ("harm","benefit","tie")),78)
            for field in ("value","terminal"):
                def mean(k):
                    return table["fork."+name+"."+k][field]["mean"]
                self.assertAlmostEqual(mean("both"),mean("generate")+mean("approve")+mean("interaction"))
        for field in ("value","terminal"):
            self.assertAlmostEqual(table["acceleration"][field]["mean"],
                                   table["step4"][field]["mean"]-table["step3"][field]["mean"])
        with patch.object(effects.check_screen, "compute", return_value={}):
            with self.assertRaises(ValueError):
                effects.report(meta,rows)
