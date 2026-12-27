import unittest
from fractions import Fraction as Q
import json

import nomination
import loop
import supply
import gate
from test_lag_transfer import sample


class Selection(unittest.TestCase):
    def test_front_runner_not_best_offer(self):
        wave = [[Q(1),Q(-1)],[Q(1),Q(-1)],[Q(-4),Q(4)],[Q(-4),Q(4)]]
        pick = supply.trial(wave,2)
        self.assertEqual(pick["action"],"W")
        self.assertEqual(pick["gain"],"-2")
        self.assertEqual(pick["oracle"],"4")
        rows = nomination.select(wave*5,2)
        self.assertEqual(nomination.judge(gate.FIXED,rows,"cold")[0].gain,-2)

    def test_ties_and_zero(self):
        wave = [[Q(0)]*9 for _ in range(4)]
        wave[2][-1] = Q(9)
        t = supply.trial(wave,9)
        self.assertEqual((t["action"],t["oracle"]),("R","9/2"))
        self.assertEqual(nomination.select(wave*5,9)[0][2],0)
        self.assertEqual(nomination.judge(gate.FIXED,nomination.select(wave*5,9),"full")[0].action,"R")

    def test_denominators(self):
        bank = json.loads((loop.BASE/"supply.json").read_bytes())
        raw = [[[Q(n) for n in row] for row in group] for group in bank["offers"]]
        for name,result in supply.evaluate(raw).items():
            self.assertEqual(result,bank[name])
        result = nomination.study(bank,sample())
        for label,r in result["groups"].items():
            for v in r["controls"].values():
                self.assertEqual(Q(v["nomination_gap"])+Q(v["action_gap"])+Q(v["value"]),
                                 Q(r["ceiling"]))
                self.assertEqual(len(v["actions"]),16)
            self.assertEqual(r["controls"]["fixed"]["value"],bank["comparisons"][label]["gain"])

    def test_bad_pairs(self):
        with self.assertRaises(ValueError):
            nomination.select([[1,2]]*17,2)
        with self.assertRaises(ValueError):
            nomination.select([[1,2]]*20,3)
        with self.assertRaises(ValueError):
            nomination.compare([[gate.Outcome(True,True,True,Q(8),Q(8))]],Q(1),Q(1))
