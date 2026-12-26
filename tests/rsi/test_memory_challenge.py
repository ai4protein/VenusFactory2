"""The nested challenge can be tested without any transfer labels or model receipts."""
from itertools import permutations
from pathlib import Path
import unittest
from unittest.mock import patch

from scripts.evidence_lab import memory_challenge as study

KEEP = dict(study.dm.START, gate=10000)
ACCEPT = dict(study.dm.START, cuts=[-10001]*9)


def paths():
    return {(chain, arm): [dict(after=dict(rule=study.dm.START)) for _ in range(5)]
            for chain in study.run.CHAINS for arm in study.dm.ALL}


def historical():
    return [dict(slot=f"slot{i}", before=KEEP, proposal=ACCEPT, error=None, action="reject")
            for i in range(18)]


class Challenge(unittest.TestCase):
    def test_repeats_and_failed_slots(self):
        changes = historical()
        changes[5].update(proposal=None, action="failed", error="invalid")
        result = study.describe(changes)
        self.assertEqual((result["distinct_changes"], result["repeated_changes"]), (1, 16))
        self.assertEqual(result["repeated_proposals"], 16)
        self.assertEqual(result["failed_slots"], {"slot5": "invalid"})
        panel = [[(0, 0, 37)]*15]*6
        values = study.triple_gains(changes, panel)
        self.assertEqual(values[5], 0)
        self.assertEqual(values.count(37), 17)

    def test_round_only_after_subtraction(self):
        # KEEP loses 46/90 bp, ACCEPT loses 45/90 bp. Rounding the
        # separate losses first would incorrectly give a one-bp gain.
        common = [[(0, 0, 0) for _ in range(15)] for _ in range(6)]
        common[0][0] = (0, 0, 46)
        common[-1][-1] = (0, 0, -45)
        self.assertEqual(study.triple_gains(historical(), common), [0]*18)
        for positive, expected in ((90, 0), (180, 2), (181, 2)):
            common[0][0] = (0, 0, positive)
            self.assertEqual(study.triple_gains(historical(), common), [expected]*18)
        with self.assertRaises(ValueError):
            study.triple_gains(historical(), common[:-1])

    def test_permutations_and_unused_groups(self):
        gains = [[i]*18 for i in range(50)]
        groups = study.nested(gains)
        self.assertEqual(len(groups), 16)
        for index, group in enumerate(groups):
            self.assertEqual(len(group), 108)
            self.assertEqual(group[::18], list(permutations(range(3*index, 3*index+3))))
        gains[48] = [-1]*18
        gains[49] = [-2]*18
        self.assertEqual(study.nested(gains), groups)
        with self.assertRaises(ValueError):
            study.nested(gains[:-1])
        with self.assertRaises(ValueError):
            study.nested([[True]*18]*50)

    def test_all_three_errors_and_ties(self):
        data = [[(1, 1, -10), (-1, 2, 20), (2, -1, 30), (5, 5, 0)]]*2
        estimate, losses = study.assess([study.gate.INITIAL], data)
        self.assertEqual(losses, [60, 60])
        self.assertEqual(estimate["errors"], {"false_accept": 2, "false_reject": 2, "false_rollback": 2})
        self.assertEqual(estimate["regret_pp"], .15)
        self.assertAlmostEqual(sum(estimate["costs_pp"].values()), estimate["regret_pp"])
        self.assertEqual(study.assess(["keep"], data)[0]["regret_pp"], .125)
        self.assertEqual(study.assess(["update"], data)[0]["regret_pp"], .025)

    def test_paired_deletions(self):
        effect = study.contrast([100, 0, 200], [200, 200, 100], 2)
        self.assertAlmostEqual(effect["pp"], 1/3)
        self.assertEqual(effect["by_group_pp"], [.5, 1., -.5])
        self.assertEqual(effect["leave_group"], [0., .75])
        with self.assertRaises(ValueError):
            study.contrast([100], [0, 10], 1)

    def test_every_checkpoint_counts_the_same_menu(self):
        sequence = paths()
        for chain in study.run.CHAINS:
            sequence[chain, "record"][4]["after"]["rule"] = ACCEPT
            sequence[chain, "state"][4]["after"]["rule"] = KEEP
        gains = [[100]*18]*48 + [[-200]*18]*2
        result = study.judge(sequence, gains)
        self.assertEqual(result["support"]["positive_groups"], 16)
        self.assertEqual(result["support"]["negative_groups"], 0)
        self.assertEqual(result["support"]["used_triple_slots"]["beneficial"], 864)
        for series in result["arms"].values():
            self.assertEqual(len(series), 6)
            self.assertTrue(all(item["opportunities"] == 10368 for item in series))
        self.assertEqual(result["controls"]["mean"]["opportunities"], 1728)
        self.assertEqual(result["contrasts"]["state"]["leave_group"], [1., 1.])
        self.assertEqual(result["contrasts"]["G1"]["pp"], 0.)

    def test_grading_and_order(self):
        # One component reverses rank, the others preserve input order.
        items = [[i, 21-i, i, i, i, 5000 if i > 10 else 0, 0] for i in range(1, 21)]
        rows = [dict(topic=str(i), family=str(i), items=items) for i in range(151)]
        design = dict(anchor=[1, 0, 0, 0, 0], menu=[[0, 1, 0, 0, 0]]*15)
        triples, omitted = study.run.panel.chunks([r["family"] for r in rows], "external")
        metadata = dict(triples=triples, omitted=omitted)
        result = study.analyse(historical(), paths(), design, rows, metadata)
        self.assertEqual(result["triple_gain_bp"], [[5000]*18]*50)
        with self.assertRaisesRegex(ValueError, "assignment"):
            study.analyse(historical(), paths(), design, rows, dict(metadata, triples=triples[::-1]))

    def test_source_gate(self):
        with patch.object(Path, "is_file", return_value=False), patch.object(study.run, "collect") as collect:
            with self.assertRaisesRegex(ValueError, "Missing sealed input"):
                study.evaluate_sealed(Path("missing"))
            collect.assert_not_called()
        with patch.object(study.run, "inputs", return_value="tampered"):
            with self.assertRaisesRegex(ValueError, "Changed historical input"):
                study.history(Path("old"))
