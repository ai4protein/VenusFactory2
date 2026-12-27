"""Counterfactual comparisons must leave all factual prefixes unchanged."""
from fractions import Fraction as Q
import json
import unittest

import successor_exchange as ex


class Crossed(unittest.TestCase):
    def test_sealed_decisions(self):
        a = ex.gate.START
        state = ex.native_check.library.State(program=a)
        histories = []
        for b in (Q(-6), Q(3)):
            for c in (Q(-50), Q(50)):
                offer = Q(1), Q(2), b, c
                obs = ex.vote(a, (), offer)
                histories.append(ex.trial(state, ex.CONTROLS["withdraw"], offer, obs))
                self.assertTrue(obs.tried)
                self.assertEqual(obs.continuation, b>0)
        self.assertFalse(state.history)
        self.assertTrue(all(len(s.history)==1 for s in histories))
        self.assertEqual([s.program.to_data() for s in histories],
                         [a, a, ex.CONTROLS["withdraw"], ex.CONTROLS["withdraw"]])

    def test_bounds(self):
        def opportunity(b, c):
            return (Q(), Q(), Q(b), Q(c))
        offers = [opportunity(-4, 2), opportunity(4, -3), opportunity(-1, 9)]
        self.assertEqual(list(map(ex.optimum, offers)), [0, 2, 4])
        self.assertEqual(ex.best(offers*2), ex.best(offers))
        self.assertEqual(ex.best(offers[:2]), 2)
        self.assertEqual(ex.best(offers), 4)

    def test_ledger(self):
        results = json.loads(ex.loop.read(ex.loop.BASE / "exchange.json"))
        self.assertEqual([r["calls"] for r in results["rounds"]], [3, 9, 9, 9, 9])
        prefix = {}
        for row in results["decisions"]:
            self.assertEqual(row["after"], prefix.get(row["path"], False))
            entry = row["crossed"][row["assignment"]]
            prefix[row["path"]] = row["after"] or entry["choice"] == "A"
            b = {k:Q(v) for k,v in row["bounds"].items()}
            for k in ("actual", "current", "available", "all", "controls", "perfect"):
                self.assertGreaterEqual(b[k], 0)
            self.assertLessEqual(b["actual"], b["current"])
            self.assertLessEqual(b["current"], b["available"])
            self.assertLessEqual(b["available"], b["all"])
            self.assertLessEqual(max(b["all"], b["controls"]), b["perfect"])
            self.assertEqual(b["current"], ex.best(tuple(map(Q,z["offer"]))
                                                       for z in row["crossed"].values()))
        self.assertEqual(len(prefix), 9)
        self.assertEqual(results["after"]["decisions"], 24)
        self.assertEqual(results["after"]["pairings"], 216)
        self.assertEqual(results["before"]["decisions"], 21)
        self.assertEqual(results["before"]["pairings"], 135)
