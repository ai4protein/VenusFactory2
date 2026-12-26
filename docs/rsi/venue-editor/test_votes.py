"""Synthetic numerical checks for the venue-editor vote audit."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

import check_votes as votes
from test_ledger import HEAD, _fixture, _varied
from test_replay import PLAN, data, simulate


def _example(reply):
    with TemporaryDirectory() as tmp:
        base = Path(tmp)
        ledger = _fixture(base, reply)
        prompts = {p.stem: json.loads(p.read_bytes())["prompt"] for p in (base/"calls").glob("*.json")}
        return ledger, prompts


class VoteExamples(unittest.TestCase):
    def test_equal_journal_then_equal_parent_weights(self):
        sizes = [1, 3]*6
        def items(a, b):
            return [(None, None, None, value*k)
                    for k in range(1, 7) for value in (4*a, 4*b, 4*b, 4*b)]
        before = [items(0, 0), items(0, 0)]
        after = [items(100, 0), items(0, 20)]
        self.assertEqual(votes._differences(before, after, sizes), [30, 60, 90, 120, 150, 180])
        self.assertEqual(votes._differences(after, before, sizes), [-30, -60, -90, -120, -150, -180])

    def test_nearest_even_and_mean_order_for_all_three_planned_widths(self):
        rng = np.random.default_rng(582)
        for n in (10, 12, 14):
            self.assertEqual(votes._mean_vote([2.5]*n), 2)
            self.assertEqual(votes._mean_vote([-3.5]*n), -4)
            for _ in range(100):
                x = rng.integers(-10**8, 10**8, size=n) / 19
                x[-1] = n*0.5 - sum(x[:-1])
                self.assertEqual(votes._mean_vote(x.tolist()), int(np.rint(x.mean())))

    def test_counterfactual_table_and_rotated_terminal(self):
        refusal = ([1000, -5000, 7000], [-200000]*2 + [300000]*2 + [600000]*2, 0, 0)
        withdrawal = ([0]*3, [100000]*2 + [-200000]*2 + [500000]*2, 1, -400000)
        accepted = ([0]*3, [100000]*2 + [0]*2 + [-100000]*2, 2, -200000)
        results = [[refusal, withdrawal], [accepted]]
        table, moved = votes._table(votes.DEFAULT, results, "seed", False)
        self.assertEqual(moved, 0)
        self.assertEqual(table[1], [0, "R", 1, 1, 1, -2, 3, 6, 9, 0.1, 0.5, 0.7])
        self.assertEqual(table[2], [0, "W", 0, 1, 1, 1, -2, 5, 5, 0, 0, 0])
        self.assertEqual(table[-1], [1, "A", 1, 1, 1, 1, 0, -1, 1, 0, 0, 0])
        rotated, count = votes._table(votes.DEFAULT, results, "seed", True)
        self.assertEqual(count, 2)
        self.assertEqual(rotated[1][7:9], [5, 8])
        self.assertEqual(rotated[2][7:9], [6, 6])
        self.assertEqual(rotated[-1], table[-1])

    def test_terminal_error_and_realized_regret_are_distinct(self):
        for action, b, c, label, regret in (
            ("R", -5, 1, "false_refusal", 0),
            ("W", -1, 3, "false_withdrawal", 1.5),
            ("A", -3, -1, "false_acceptance", 2),
            ("R", 4, -1, "none", 2),
            ("W", -2, 0, "tie", 1),
        ):
            delta = [0]*2 + [b*100000]*2 + [c*100000]*2
            shown = votes._outer(votes.DEFAULT, action, delta, False)
            hidden = votes._outer(votes.DEFAULT, action, delta, True)
            self.assertEqual(shown["audit"], dict(terminal=[c, c], error=label, regret=regret))
            self.assertEqual(dict(shown, audit=None), hidden)


class CompleteVotes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger, cls.prompts = _example(_varied)

    def test_full_history_against_seven_arm_simulator(self):
        report = votes.verify(data(), PLAN, HEAD, self.ledger, self.prompts)
        self.assertEqual(report["requests"], len(self.prompts))
        self.assertEqual(report["logical_prompts"], 420)
        self.assertEqual(report["feedback_entries"], 840)
        self.assertGreater(report["masked_outer"], 0)
        self.assertGreater(report["visible_outer"], 0)
        self.assertEqual(report["voted_differences"]+report["zero_placeholders"], 420*6)
        for g in range(2, 6):
            actions = report["generations"][f"G{g}"]["actions"]
            self.assertEqual(set(actions), {"R", "W", "A", "failed"})
        self.assertNotIn(HEAD, json.dumps(report, allow_nan=False))

    def test_missing_and_invalid_offers(self):
        ledger, prompts = _example(simulate)
        report = votes.verify(data(), PLAN, HEAD, ledger, prompts)
        self.assertEqual(report["numerical_votes"], 12*7*4 - 7)
        self.assertEqual(report["generations"]["G1"]["actions"]["failed"], 7)

    def test_changed_votes_and_inheritance(self):
        for key, generation, reason, mutate in (
            ("1-real", 1, "six differences", lambda r: r.update(differences=[1]*6)),
            ("1-fixed", 5, "six differences", lambda r: r["differences"].__setitem__(
                5, r["differences"][5]+1)),
            ("2-masked", 3, "outer action", lambda r: r.update(action="incorrect")),
            ("3-rotated", 2, "installation", lambda r: r.update(installed=None)),
            ("4-hidden", 4, "parent", lambda r: r.update(parent=None)),
            ("5-same", 3, "reassigned", lambda r: r.update(reassigned=-1)),
        ):
            with self.subTest(arm=key):
                changed = deepcopy(self.ledger)
                mutate(changed["history"][key][generation-1])
                with self.assertRaisesRegex(ValueError, reason):
                    votes.verify(data(), PLAN, HEAD, changed, self.prompts)

    def test_tampered_feedback_bytes(self):
        for arm in ("rotated", "real", "hidden"):
            slot = self.ledger["history"][f"1-{arm}"][4]["slot"]
            body = json.loads(self.prompts[slot][len(HEAD):])
            if arm == "rotated":
                body["previous"][0]["table"][0][3] += 1
            else:
                note = next(n for n in body["previous"] if n["outer"] is not None)
                note["outer"]["audit"] = {} if arm == "hidden" else None
            changed = dict(self.prompts)
            changed[slot] = HEAD + json.dumps(body, separators=(",", ":"), sort_keys=True)
            with self.subTest(arm=arm), self.assertRaisesRegex(ValueError, "prompt"):
                votes.verify(data(), PLAN, HEAD, self.ledger, changed)


if __name__ == "__main__":
    unittest.main()
