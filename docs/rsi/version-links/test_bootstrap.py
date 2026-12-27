"""First-trigger counts are exact diagnostics, not independent observations."""
from fractions import Fraction as Q
import unittest

import bootstrap as b
import replacement as m
import revision as r


class Bootstrap(unittest.TestCase):
    def test_prefixes(self):
        table = [[["R"]*3 for _ in range(7)] for _ in range(5)]
        for g in range(5):
            table[g][0][0] = "W"
        table[0][1][1] = "A"
        stats = b.first_events(table)
        # Episode zero in prefix, episode one first, or both.
        self.assertEqual(stats["sequences"][0]["entered"],1800)
        self.assertEqual(stats["sequences"][0]["installed"],0)
        self.assertEqual(stats["sequences"][1]["first_1"],360)
        self.assertEqual(stats["silent"],2520-1800-360+240)

    def test_forced_record(self):
        offers = [(Q(-1),Q(-1),Q(1),Q(2)),None,None]
        state = b.forced_first("joint",offers)
        self.assertEqual(dict(state.history[0].entry),{False:Q(3,2)})
        self.assertEqual(dict(state.history[0].keep),{(False,True):Q(2)})

    def test_identical_offers(self):
        programs = {k:r.ZERO for group in r.schedule() for k in group}
        programs["zero"] = r.ZERO
        def constant(label,number):
            return (Q(number),)*4
        for policy in b.MODES:
            d = b.initialized(policy,"carry",programs,constant)
            self.assertEqual(d["terminal"],"11/2")
            self.assertTrue(all(row["action"]=="A" for row in d["rows"][:3]))
            self.assertEqual(dict(d["after_first"]["actions"]),{
                "A" if policy=="accept" else "R":12})

    def test_missed_when_continuation_would_be_unprofitable(self):
        o = m.exposure.Outcome(False,False,True,Q(1),Q(-2))
        row = m.line(1,0,"zero","k",[Q()]*4,[Q(),Q(),Q(1),Q(-2)],o,0)
        costs = b.costs([row])
        self.assertEqual(costs["missed"],0)
        self.assertEqual(costs["oracle_missed"],1)
        self.assertEqual(costs["oracle_loss"],"1/2")
