"""Conservation of error costs, budget attrition and sample identity."""
import unittest

from scripts.evidence_lab import stress_attribution as audit, attribute_upgrades as upgrades

p = upgrades.p


class Explanations(unittest.TestCase):
    def test_missed_and_harmful_upgrades(self):
        trials = [(-1, 2, 100), (-1, 2, -50), (1, -2, 50), (0, 0, 0)]
        def row(act, src=p.INITIAL, dst=p.AVERAGE):
            return upgrades.decision(dict(action=act, before=src, proposal=dst, signals=[1, 2]), trials)
        rejected, accepted = row("reject"), row("accept")
        harmful = row("accept", p.AVERAGE, p.INITIAL)
        self.assertEqual(rejected["outcome"], "false_reject")
        self.assertEqual(rejected["choice_changes"], 2)
        self.assertEqual(rejected["gain_bp"], 50)
        self.assertEqual(row("rollback")["outcome"], "false_rollback")
        self.assertEqual(accepted["outcome"], "beneficial_accept")
        self.assertEqual(harmful["outcome"], "false_accept")
        stats = upgrades.summary([rejected, accepted, harmful,
                                  upgrades.decision(dict(action="failed", error="fail"), trials)], 4)
        self.assertEqual(stats["valid"], 3)
        self.assertEqual(stats["admitted_pp"], 0)
        self.assertEqual(stats["potential_pp"], 100/1600)
        self.assertEqual(stats["missed_pp"], 50/1600)
        self.assertEqual(stats["harm_pp"], 50/1600)

    def test_no_cost_change_is_not_a_benefit(self):
        row = dict(action="accept", before=p.INITIAL, proposal=p.AVERAGE, signals=[1, 1])
        examples = [
            ("same_actions", [(1, 1, 10)]),
            ("same_choices", [(-1, -1, 10)]),
            ("same_losses", [(-1, 2, 0)]),
            ("offsetting", [(-1, 2, -10), (-1, 2, 10)])]
        for status, data in examples:
            self.assertEqual(upgrades.decision(row, data)["outcome"], status)

    def test_correspondence(self):
        triple = [(0, 1, 2), (5, 6, -3)]
        self.assertEqual(audit.correspondence([[triple]], [[triple]])["centered_correlation"], 1)
        null = p.shuffle(triple, "foo")
        self.assertEqual(audit.correspondence([[triple]], [[null]])["centered_correlation"], -1)
        with self.assertRaises(ValueError):
            audit.correspondence([[triple]], [[triple[::-1]]])

    def test_same_questions_required_for_purge(self):
        r = dict(family="A", topic="q", year=2021, gold=2, hits=[0]*9)
        for key in ("gold", "topic", "family", "year"):
            with self.assertRaises(ValueError):
                audit.later_only([r], [{**r, key: 1 if key == "gold" else 2022 if key == "year" else "X"}])
        v = dict(r, hits=[1]*9)
        self.assertEqual(audit.later_only([r], [v]), {"A": [v]})

    def test_recovery_denominator(self):
        f = {k: [dict(hits=list(range(9)), gold=10)] for k in "abc"}
        paths = {(c, arm): [dict(after=p.INITIAL)] for c in audit.run.CHAINS for arm in audit.run.ALL}
        recovery = audit.coverage(f, [["a", "b", "c"]], list("abcdefghi"), paths)
        self.assertEqual(recovery["fixed_percent"]["g"], 60)
        self.assertEqual(recovery["decisions_percent"]["initial"], recovery["decisions_percent"]["oracle"])

    def test_lagged_memory_vs_replayed_policy(self):
        chains = audit.run.CHAINS
        history = {(c, "truth"): [dict(before=p.INITIAL)] + [dict(before=p.AVERAGE)]*3 for c in chains}
        blocks = {c: [[[(-1, 2, 100)]]] * 8 for c in chains}
        result = upgrades.development_memory(history, blocks)
        self.assertEqual([r["total"] for r in result], [12, 24, 36])
        self.assertEqual([r["changed_choice"] for r in result], [12, 12, 12])
        self.assertEqual(result[0]["original_regret_pp"], 1)
        self.assertEqual(result[0]["replayed_regret_pp"], 0)

    def test_missing_usage(self):
        counts = {arm: [] for arm in ("shared", *audit.run.ARMS)}
        counts["truth"].append(dict(version=None, error="timeout", input_tokens=3))
        total = audit.accounting(counts)["all"]
        self.assertEqual((total["known"]["input_tokens"], total["missing"]["total_tokens"]), (3, 1))
        self.assertEqual(total["transport_errors"], 1)
