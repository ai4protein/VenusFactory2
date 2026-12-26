"""Budget and utility checks for the diagnostic companion, using artificial examples."""
import unittest
from unittest.mock import patch

from scripts.evidence_lab import memory_diagnostics as d

dm = d.dm


class Diagnostics(unittest.TestCase):
    def test_missed_benefits_and_harm_are_separate(self):
        def r(a, v):
            return dict(error=None, rule_decision=a, rule_gain=v)
        records = [r("reject", 2), r("rollback", 3), r("accept", 4), r("accept", -1),
                   r("reject", -5), r("rollback", -1), r("accept", 0), dict(error="timeout")]
        summary = d.decompose(records, "rule")
        self.assertEqual((summary["failed"], summary["slots"]), (1, 8))
        self.assertEqual(summary["counts"]["neutral_accept"], 1)
        self.assertEqual(summary["pp"], dict(realized=.375, rejected=.25, reversed=.375,
                                              harmed=.125, potential=1.125, proposed=.25))

    def test_unknown_usage_never_zero(self):
        def request(total):
            return dict(version="test", seconds=1, reconnections=1, https_retry=False,
                        error=None, **{k: total for k in d.COUNTERS})
        result = d.accounting({"x-shared": request(42), "x-record": request(None)})
        self.assertEqual(result["all"]["slots"], 2)
        self.assertEqual(result["all"]["usage"]["total_tokens"], 42)
        self.assertIsNone(result["record"]["usage"]["total_tokens"])
        self.assertEqual(result["record"]["unknown"]["total_tokens"], 1)

    def test_ratio_and_decision_changes(self):
        self.assertEqual(d.response_signature([14, 0, 4, 2, 0]), (7, 0, 2, 1, 0))
        delta = d.changes((["rollback", "reject", "accept"], [0, 0, 2]),
                          (["reject", "accept", "rollback"], [0, 1, 0]))
        self.assertEqual(delta, dict(actions=3, choices=2, better=1, worse=1, n=3))

    def test_exposure_replays_current_rule_on_past_signals(self):
        policy = dict(dm.START, gate=10000)
        a = dict(rule=dm.START, weights=dm.BANK[0])
        b = dict(rule=policy, weights=dm.BANK[0])
        event = dm.triage(dm.START, (2, 2, 10))
        first = dict(before=a, after=b, proposal=b, error=None, upgrade=event,
                     rank=event, anchor_check=event)
        next_round = dict(first, before=b, upgrade=dm.triage(policy, (2, 2, 10)))
        paths = {(c, arm): [first]+[next_round]*4 for c in d.run.CHAINS for arm in dm.ALL}
        panels = [[[(2, 2, 10)]]]*15
        with patch.object(d.run.panel, "prepare", return_value=(panels, [])):
            report = d.exposure(paths, None, dict(menu=[dm.BANK[1]]))
        self.assertEqual(report["same_path_diagnostics"][0],
                         dict(generation=2, different_inputs=6, changed_past_actions=18))
        self.assertEqual(report["post_shared_search"]["record"]["outside_bank"], 0)

    def test_unchanged_policies_match_predefined_loss(self):
        anchor = dict(rule=dm.START, weights=dm.BANK[0])
        paths = {(c, arm): [dict(after=anchor)]*5 for c in d.run.CHAINS for arm in dm.ALL}
        rows = [dict(topic=str(k), family=str(k), items=[
            [j+1, 20-j, j+1, j+1, j+1, 10000, 10000] for j in range(20)]) for k in range(3)]
        grades = dict(triples=[["0", "1", "2"]], results=dict(arms={
            a: dict(risk=dict(trajectory=[0]*6)) for a in dm.ALL}))
        design = dict(anchor=dm.BANK[0], menu=dm.BANK[1:])
        out = d.external(paths, design, rows, grades, strict=False)
        self.assertEqual(out["relative_to_record"]["state"]["choices"], 0)
        self.assertEqual(out["controls"]["average"], 0)
        grades["results"]["arms"]["record"]["risk"]["trajectory"][-1] = .01
        with self.assertRaisesRegex(ValueError, "Components"):
            d.external(paths, design, rows, grades, strict=True)
