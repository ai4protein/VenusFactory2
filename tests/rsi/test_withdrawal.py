"""Hand-calculated withdrawal costs and numerical ranking checks."""
import unittest
from unittest.mock import patch

from scripts.evidence_lab import withdrawal as study


class Trial(unittest.TestCase):
    def test_opportunity_costs(self):
        # x <= gate blocks even a later gain. A switch is charged while active.
        rule = dict(gate=0, carry=0, cuts=[0]*9)
        panel = [(0, 200, 100), (100, -50, 200), (100, -50, -300), (100, 50, -400)]
        v = study.costs(rule, panel)
        self.assertEqual(v["loss_pp"], (300+250+50+400)/800)
        self.assertEqual(v["final_pp"], (100+200+400)/400)
        self.assertEqual(v["withdraw_pp"], (-200+300)/800)
        self.assertEqual(v["counts"]["withdraw"], 2)
        self.assertEqual(v["counts"]["reject"], 1)
        self.assertEqual(v["counts"]["continue"], 1)
        self.assertEqual(v["counts"]["withdraw_help"], 1)
        self.assertEqual(v["losses_bp"], dict(trial_harm=100, reject_trial=200, reject_final=100,
                                               withdraw_harm=200, continue_harm=400))

    def test_gate_precedes_audit_and_never_sees_outcome(self):
        with patch.object(study.dm.gate, "act", wraps=study.dm.gate.act) as decide:
            self.assertTrue(study.trial(study.dm.START, -10000))
            decide.assert_not_called()
            study.costs(study.dm.START, [(10, 5, -300), (10, 5, 240)])
            self.assertEqual([call.args[1:] for call in decide.call_args_list], [(10, 5)]*2)

    def test_no_withdrawal_controls(self):
        for name, loss in (("keep", .25), ("replace", .5)):
            v = study.costs(name, [(1, 100, -200), (-1, 0, 0)])
            self.assertEqual(v["loss_pp"], loss)
            self.assertEqual(v["withdraw_pp"], 0)
        self.assertRaises(ValueError, study.costs, "keep", [])

    def test_panel_ranks_and_top_ten(self):
        entries = [[i]*5 + ([5000, 0] if i <= 10 else [10000, 10000]) for i in range(1, 22)]
        data = dict(meta={}, rows=[dict(topic=111, pools=[entries]*9)])
        bank = study.dm.BANK
        design = dict(anchor=bank[0], menu=bank[1:])
        row = study.pooled(data, design)["rows"][0]
        self.assertEqual(row["graded"], [[5000]*16]*9)
        self.assertEqual(row["strict"], [[0]*16]*9)
        entries[0][0] = 10
        self.assertRaises(ValueError, study.pooled, data, design)

    def test_relative_acceleration(self):
        # Better G5 and positive own acceleration can conceal faster control gains.
        panels = {}
        for arm in ("record", "state", "replay"):
            for chain in study.run.CHAINS:
                v = [6, 5, 4.5, 4, 3, 2] if arm == "record" else [6, 5, 5, 4.8, 3, 2.1]
                panels[f"{chain}-{arm}"] = [[dict(loss_pp=x)]*4 for x in v]
        effects = study.contrasts(panels)
        self.assertAlmostEqual(effects["end_replay"]["pp"], .1)
        self.assertAlmostEqual(effects["accel_replay"]["pp"], -1.5)

    def test_null_effects_and_disjoint_periods(self):
        pool = [[1000]*16 for _ in range(9)]
        changes = [dict(before=study.dm.START, proposal=dict(study.dm.START, gate=i),
                        error=None, slot=str(i)) for i in range(18)]
        self.assertEqual(study.periods(pool, changes), [[0]*18]*3)
        self.assertRaises(ValueError, study.periods, pool[1:], changes)
        pool[0][2] = 10001
        self.assertRaises(ValueError, study.periods, pool, changes)

    def test_two_independent_computations(self):
        from scripts.evidence_lab import check_withdrawal as audit
        changes = [dict(before=study.dm.START, proposal=dict(study.dm.START, gate=j*100-800),
                        error=None, slot=str(j)) for j in range(18)]
        keys = [(audit.rule_key(v["before"]), audit.rule_key(v["proposal"])) for v in changes]
        rules = {name: [study.dm.START]+[dict(study.dm.START,
                 gate=g*(1+int(name[0]))*50) for g in range(5)] for name in audit.TAGS}
        other = {name: [audit.rule_key(r) for r in path] for name, path in rules.items()}
        rows = [dict(topic=i, graded=[[(j*j+k*i+j*k)%17*500 for j in range(16)]
                                     for k in range(9)]) for i in (111, 124, 126)]
        expected = audit.reconstruct(rows, keys, other, "graded")
        actual = study.analyse(rows, changes, rules, "graded")
        self.assertLess(audit.compare(expected, actual, "fixture"), 1e-12)
        self.assertFalse(actual["support"]["sufficient"])
