"""Distinguish pre-trial rejection from withdrawal after trial use."""
from itertools import product
import unittest

from scripts.evidence_lab import withdrawal_gate as model


class TrialThreshold(unittest.TestCase):
    def test_same_terminal_outcome_different_trial_cost(self):
        immediate = dict(gate=0, carry=17, cuts=[0]*9)
        delayed = dict(immediate, gate=-10001, cuts=[10000]*6+[0]*3)
        points = [-10000, -1, 0, 1, 10000]
        for x, y, z in product(points, repeat=3):
            self.assertEqual(model.trial.retain(immediate, x, y), model.trial.retain(delayed, x, y))
            self.assertEqual(model.trial.costs(immediate, [(x,y,z)])["final_pp"],
                             model.trial.costs(delayed, [(x,y,z)])["final_pp"])
        a, b = (model.trial.costs(r, [(0, -1000, 0)]) for r in (immediate, delayed))
        self.assertEqual(a["loss_pp"], 0)
        self.assertEqual(b["loss_pp"], 5)

    def test_first_threshold_ties_and_cost(self):
        rule = model.run.dm.START
        for values in ([], [(1, 0, 0)], [(1, 100, 200)]):
            self.assertEqual(model.fit(rule, values)["gate"], -10001)
        history = [(-7, -100, 0), (5, -200, 0), (6, 100, 150)]
        self.assertEqual(model.fit(rule, history),
                         dict(gate=5, slots=3, loss_sum_bp=0, candidates=4))

    def test_later_outcomes_leave_prefix_unchanged(self):
        def path(value):
            rows = [dict(after=dict(rule=model.run.dm.START), error=None,
                         upgrade=dict(gains=[0, 0, 0])) for _ in range(4)]
            rows[3]["error"] = "timeout"
            rows.append(dict(after=dict(rule=model.run.dm.START), error=None,
                             upgrade=dict(gains=[5, value, value])))
            return model.training({(c, "record"): rows for c in model.run.CHAINS})["1"]
        a, b = path(-100), path(100)
        self.assertEqual(a[:5], b[:5])
        self.assertNotEqual(a[5]["fitted"]["gate"], b[5]["fitted"]["gate"])
        self.assertEqual(a[5]["fitted"]["slots"], 4)

    def test_mechanism_does_not_duplicate_shared_request(self):
        rule = dict(rule=model.run.dm.START)
        action = dict(action="rollback", cost=5)
        row = dict(slot="shared", after=rule, proposal=rule, upgrade=action,
                   anchor_check=action, rank=action, error=None)
        branches = {"1-record": [row, dict(slot="other", error="invalid_program")],
                    "1-state": [row], "1-empirical": [dict(row, slot=None)]}
        report = model.mechanism(branches)["physical"]
        self.assertEqual(report["slots"], 2)
        self.assertEqual(report["failed"], 1)
        self.assertEqual(report["after"]["gate"], {"-10001": 1})
