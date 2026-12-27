"""Synthetic common-history comparisons. No stored records are required."""

from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from agent.scientist.evidence_lab.sequential_review import Policy
from challenge import compare


class Challenge(TestCase):
    def test_strict_ties_and_empty_selected_history(self):
        rows = [[0, 0, 0, 9], [0, 0, 0, -9]]
        out = compare(rows, Policy())
        self.assertEqual(set(out), {"default_fixed", "default_fit", "prior_fixed",
                                    "prior_fit", "prior_selected"})
        refused = dict(prefix=rows[1], cuts=[0, 0, 0], votes=[False] * 3,
                       action=0, costs=[0] * 6, realized=0)
        kept = dict(prefix=rows[1], cuts=[-1] * 3, votes=[True] * 3,
                    action=3, costs=[0, 0, 0, 0, 0, 9], realized=-9)
        for name in ("default_fixed", "prior_fixed", "prior_selected"):
            self.assertEqual(out[name], [refused])
        for name in ("default_fit", "prior_fit"):
            self.assertEqual(out[name], [kept])

    def test_calibration_uses_fixed_default_history_only(self):
        # The first row has two positive shadow votes after a refusal.
        # The supplied prior would decline the only default retention.
        train = [[0, 2, 0, 30], [1, -1, 0, 30], [1, 0, -1, 30], [1, 0, 0, 30]]
        test = [[0, 0, 0, -80], [1, 0, 0, 7], [2, 0, 0, 0], [3, 0, 0, 0]]
        prior = Policy(cuts=(2, 2, 2))
        fitted = []
        calibrate = Policy.calibrate

        def record(rule, history):
            fitted.append((rule, [list(r.prefix) + [r.follow_up] for r in history],
                           [r.review.action for r in history]))
            return calibrate(rule, history)

        with patch.object(Policy, "calibrate", record):
            out = compare(train + test, prior)
        actions = ["refuse", "withdraw", "restore", "retain"]
        self.assertCountEqual(fitted, [(Policy(), train, actions), (prior, train, actions),
                                       (prior, train[-1:], ["retain"])])
        for name, cuts in (("prior_selected", [0] * 3), ("prior_fixed", [2] * 3),
                           ("prior_fit", [-1] * 3)):
            self.assertEqual([r["cuts"] for r in out[name]], [cuts] * len(test))
        for series in out.values():
            self.assertEqual([r["prefix"] for r in series], test)

    def test_no_follow_up_leakage_or_state_across_offers(self):
        rows = [[0, 0, 0, 20], [0, 0, 0, 20], [0, 0, 0, -500], [0, 0, 0, 2]]
        prior = Policy(cuts=(2, 2, 2))
        saved = deepcopy(rows)
        original = compare(rows, prior)
        self.assertEqual(rows, saved)
        changed = deepcopy(rows)
        changed[2][-1] = 500
        altered = compare(changed, prior)
        for name, series in original.items():
            self.assertEqual(series[1], altered[name][1])
            for key in ("cuts", "action", "votes"):
                self.assertEqual(series[0][key], altered[name][0][key])
        self.assertEqual(compare(rows, prior), original)
        self.assertEqual(prior.cuts, (2, 2, 2))

    def test_six_distinct_reached_errors_preserve_raw_units(self):
        test = [[0, 1, -2, 0], [1, -3, 0, 0], [1, -2, 3, 0],
                [3, 1, -3, 0], [1, 3, -4, 6], [1, 1, 2, -5]]
        out = compare([[0] * 4 for _ in test] + test, Policy())
        for series in out.values():
            self.assertEqual([r["action"] for r in series], [0, 1, 1, 3, 2, 3])
            for i, loss in enumerate((1, 3, 3, 3, 6, 5)):
                costs = [0] * 6
                costs[i] = loss
                self.assertEqual(series[i]["costs"], costs)
                _, b, c, d = test[i]
                self.assertEqual(series[i]["realized"] + loss, max(0, b, b+c, b+c+d))

    def test_reject_incomplete_or_invalid_input(self):
        row = [0, 0, 0, 0]
        for bad in (None, [], [row], [row] * 3, (row, row), [row, None],
                    [row[:3], row], [row, row + [0]], [row, tuple(row)],
                    [[True, 0, 0, 0], row], [row, [0, 0, 0, 1.0]],
                    [row, [0, 0, 0, 10**9 + 1]]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                compare(bad, Policy())
        with self.assertRaises(ValueError):
            compare([row, row], None)
