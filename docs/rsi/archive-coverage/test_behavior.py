from unittest import TestCase
from dataclasses import replace
from fractions import Fraction

import behavior as b
from procedure import Rule, NEVER, ALWAYS

class Grid(TestCase):
    def setUp(self):
        self.test = b.grid([[3,3,3,3] for _ in range(12)])

    def delta(self,rule):
        return b.changes(b.evaluate(NEVER,self.test),b.evaluate(rule,self.test))

    def test_unused_votes(self):
        changed = self.delta(Rule(dict(entry=0,keep=1)))
        self.assertEqual(changed["calibrated"],dict(entry=0,forced=192,path=0))
        self.assertEqual(changed["response"],0)
        self.assertEqual(self.delta(ALWAYS)["cold"],dict(entry=16,forced=64,path=64))

    def test_calibration(self):
        warm = self.delta(Rule(dict(entry="n",keep=0)))
        self.assertEqual(warm["cold"]["path"],0)
        self.assertGreater(warm["response"],0)
        self.assertEqual(warm["current_sensitive"],warm["response"])
        self.assertEqual(warm["calibrated"]["entry"]*4,warm["response"])

    def test_audit_irrelevant(self):
        changed = replace(self.test,targets=tuple(replace(v,audit=Fraction(-1))
                                                 for v in self.test.targets))
        rule = Rule(dict(entry="avg",keep=["sub","prefix_delta","trial_delta"]))
        self.assertEqual(b.evaluate(rule,self.test),b.evaluate(rule,changed))
