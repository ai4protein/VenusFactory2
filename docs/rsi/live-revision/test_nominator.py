import json
import unittest
from fractions import Fraction as Q

import nominator as n
from loop import BASE


def offers():
    first = [[0]*9,[0]*9,[0,6]+[0]*7,[0,4]+[0]*7]
    return first+[[0]*9 for _ in range(16)]


class Memory(unittest.TestCase):
    def test_refused(self):
        sample = offers()
        full = n.choose(sample,"linked")
        self.assertEqual(full[0]["action"],"R")
        self.assertEqual(full[1]["choice"],1)
        for key in ("selected","trials","cold","missed"):
            self.assertEqual(n.choose(sample,key)[1]["choice"],0)
        self.assertEqual(n.choose(sample,"linked",1)[1]["choice"],2)

    def test_history_not_current(self):
        a = offers()
        b = offers()
        b[6][3] = b[7][3] = 100
        for name in ("linked","trials","cold","selected"):
            self.assertEqual(n.choose(a,name)[:2],n.choose(b,name)[:2])
        self.assertEqual(n.choose(b,"linked")[2]["choice"],3)

    def test_jackknife(self):
        grid = [[Q(1 if (i,j)==(2,3) else 0) for j in range(4)] for i in range(4)]
        outcome = n.compare(grid,[[Q(0)]*4 for _ in range(4)])
        self.assertFalse(outcome["positive"])
        self.assertEqual(outcome["mean"],"1/16")
        self.assertEqual(outcome["omit_panel"][2],"0")
        self.assertEqual(outcome["omit_wave"][3],"0")

    def test_ledger(self):
        source = json.loads((BASE/"supply.json").read_bytes())
        report = n.run(source)
        self.assertEqual(len(report["paths"]),16)
        self.assertEqual(report["achieved"]["cold"]["mean"],
                         source["comparisons"]["enriched"]["gain"])
        for name,paths in report["paths"].items():
            returns = [Q(item["gain"]) for row in paths for item in row[1:]]
            self.assertEqual(sum(returns)/16,Q(report["achieved"][name]["mean"]))
