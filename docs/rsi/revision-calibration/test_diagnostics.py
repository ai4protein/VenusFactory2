"""Hand calculations and exhaustive synthetic eight-slot checks."""

from copy import deepcopy
from itertools import product
import json
import unittest

from diagnostics import describe


def _row(action, current, proposal, previous=None):
    # Slots 0 and 1 are hits. Encode each desired count with two distinct slots.
    pairs = [[2, 3], [0, 2], [0, 1]]
    return dict(action=action, current=pairs[current],
                proposal=None if proposal is None else pairs[proposal],
                previous=None if previous is None else pairs[previous],
                truth=[1, 1, 0, 0, 0, 0, 0, 0])


class DiagnosticsTest(unittest.TestCase):
    def test_error_witness_and_best_option_differ(self):
        rows = [_row("retain", 0, 2, 1), _row("accept", 2, 1, 1),
                _row("rollback", 1, 2, 0), _row("accept", 0, 1, 2)]
        result = describe([rows])
        self.assertEqual(result["means"], dict(current_hits=0.75, selected_hits=0.5,
                                                best_available_hits=2, change=-0.25,
                                                error_cost=1, regret=1.5))
        a = result["actions"]
        for act in a.values():
            self.assertEqual(act["error"], dict(journals=1, episodes=1, rate=0.25))
        self.assertEqual(a["retain"]["mean_error_cost"], 0.5)
        self.assertEqual(a["accept"]["mean_error_cost"], 0.25)
        self.assertEqual(a["rollback"]["mean_error_cost"], 0.25)
        self.assertEqual(a["accept"]["success"]["episodes"], 1)
        self.assertEqual(a["accept"]["error_rate_when_chosen"], 0.5)
        missed = result["missed"]
        self.assertEqual(missed["accept"]["mean_cost"], 1)
        self.assertEqual(missed["rollback"]["mean_cost"], 0.5)
        self.assertEqual(missed["rollback"]["missed"]["episodes"], 2)
        self.assertEqual(missed["rollback"]["unchosen"]["episodes"], 3)

    def test_unequal_journals_and_icc(self):
        # Changes by journal are [2] and [-2,0,-1]. Equal journal mean is
        # 1/2 but the pooled mean used for ANOVA is -1/4.
        groups = [[_row("accept", 0, 2)],
                  [_row("accept", 2, 0), _row("accept", 1, 1), _row("accept", 2, 1)]]
        original = deepcopy(groups)
        out = describe(groups)
        self.assertEqual(groups, original)
        self.assertEqual((out["journals"], out["episodes"]), (2, 4))
        self.assertEqual(json.loads(json.dumps(out, allow_nan=False)), out)
        self.assertEqual(out["concentration"], dict(smallest=1, largest=3,
                                                   largest_share=0.75, sum_squared_shares=0.625))
        self.assertEqual(out["means"]["change"], 0.5)
        self.assertEqual(out["actions"]["accept"]["error_rate_when_chosen"], 1 / 3)
        self.assertEqual(out["actions"]["accept"]["error"]["journals"], 1)
        self.assertEqual(out["actions"]["accept"]["error"]["rate"], 1 / 3)
        c = out["change"]
        self.assertEqual(c["histogram"], {"-2": 1, "-1": 1, "0": 1, "1": 0, "2": 1})
        self.assertEqual(c["equal_journal_histogram"],
                         {"-2": 1 / 6, "-1": 1 / 6, "0": 1 / 6, "1": 0, "2": 0.5})
        self.assertEqual(c["journal_variance"], 4.5)
        self.assertAlmostEqual(c["episode_variance"], 35 / 12)
        self.assertEqual(c["icc"], dict(estimate=23 / 29, reason=None, ms_between=6.75,
                                         ms_within=1.0, n0=1.5))
        self.assertEqual(out, describe([list(reversed(group)) for group in reversed(groups)]))

    def test_unavailable_rollback_and_unordered_pair(self):
        hold = _row("retain", 2, 2)
        hold["proposal"] = [1, 0]
        out = describe([[hold], [_row("retain", 1, 0)]])
        a = out["actions"]
        self.assertEqual(a["rollback"]["available"]["episodes"], 0)
        self.assertIsNone(a["rollback"]["error_rate_when_chosen"])
        self.assertEqual(a["accept"]["distinct"]["episodes"], 1)
        self.assertEqual(a["retain"]["distinct"]["episodes"], 1)
        self.assertEqual(a["retain"]["success"]["episodes"], 1)
        self.assertEqual(a["retain"]["tie"]["episodes"], 1)
        self.assertEqual(a["accept"]["opportunity_harm"]["journals"], 1)
        self.assertEqual(out["missed"]["rollback"]["mean_cost"], 0)
        self.assertEqual(out["means"]["regret"], 0)

    def test_negative_undefined_and_unit_icc(self):
        a, b = _row("accept", 1, 0), _row("accept", 0, 1)
        for groups, value in (([[a, b], [a, b]], -1), ([[a, a], [b, b]], 1)):
            self.assertEqual(describe(groups)["change"]["icc"]["estimate"], value)
        for groups, reason in (([[a, b]], "one_journal"),
                               ([[a], [b]], "no_within_journal_degrees_of_freedom"),
                               ([[a], [a, a]], "constant_change")):
            icc = describe(groups)["change"]["icc"]
            self.assertIsNone(icc["estimate"])
            self.assertEqual(icc["reason"], reason)
        single = describe([[a]])["change"]
        self.assertIsNone(single["journal_variance"])
        self.assertIsNone(single["episode_variance"])

    def test_only_rollback_available(self):
        rows = [_row("retain", 0, None, 2), _row("retain", 1, None, 0),
                _row("rollback", 1, None, 2), _row("rollback", 2, None, 1)]
        out = describe([rows])
        accept = out["actions"]["accept"]
        self.assertEqual(accept["available"]["episodes"], 0)
        self.assertEqual(accept["opportunity_tie"]["episodes"], 0)
        self.assertIsNone(accept["error_rate_when_chosen"])
        self.assertEqual(out["missed"]["accept"]["unchosen"]["episodes"], 0)
        self.assertEqual(out["missed"]["accept"]["missed"]["episodes"], 0)
        self.assertEqual(out["missed"]["rollback"]["mean_cost"], 0.5)
        for name in ("retain", "rollback"):
            self.assertEqual(out["actions"][name]["error"]["episodes"], 1)
            self.assertEqual(out["actions"][name]["success"]["episodes"], 1)
        self.assertEqual(out["means"]["best_available_hits"], 1.75)
        self.assertEqual(out["means"]["regret"], 0.75)
        self.assertEqual(out["means"]["error_cost"], 0.75)

    def test_no_switch_available(self):
        out = describe([[_row("retain", 2, None)]])
        self.assertEqual(out["actions"]["retain"]["distinct"]["episodes"], 0)
        self.assertEqual(out["actions"]["retain"]["tie"]["episodes"], 1)
        self.assertEqual(out["actions"]["retain"]["success"]["episodes"], 0)
        self.assertEqual(out["means"]["best_available_hits"], 2)
        self.assertEqual(out["means"]["regret"], 0)
        self.assertEqual(out["means"]["error_cost"], 0)
        for name in ("accept", "rollback"):
            self.assertEqual(out["missed"][name]["mean_cost"], 0)
            self.assertEqual(out["actions"][name]["available"]["journals"], 0)
            with self.assertRaises(ValueError):
                describe([[_row(name, 1, None)]])
        with self.assertRaises(ValueError):
            describe([[_row("accept", 0, None, 2)]])

    def test_exhaustive_disjoint_pairs(self):
        # Each independent pair has hit counts 0/1/2 with frequencies 1/2/1.
        # P(A > H) = 5/16. P(H > A and H > R) = (2 + 9)/64.
        groups = []
        for act in ("retain", "accept", "rollback"):
            groups.append([dict(action=act, current=[0, 1], proposal=[2, 3],
                                previous=[4, 5], truth=list(y))
                           for y in product((0, 1), repeat=8)])
        out = describe(groups)
        self.assertEqual(out["means"]["change"], 0)
        self.assertEqual(out["actions"]["retain"]["opportunity_gain"]["rate"], 11 / 64)
        for act in ("accept", "rollback"):
            table = out["actions"][act]
            self.assertEqual(table["opportunity_harm"]["rate"], 5 / 16)
            self.assertEqual(table["opportunity_gain"]["rate"], 5 / 16)
            self.assertEqual(table["error_rate_when_chosen"], 5 / 16)
            self.assertEqual(table["error"]["journals"], 1)
            self.assertEqual(table["opportunity_harm"]["journals"], 3)

    def test_invalid_records(self):
        r = _row("retain", 0, 1)
        for bad in ([], [[], [r]], None, [[None]], [r], [(r,)], [[{}]]):
            with self.assertRaises(ValueError):
                describe(bad)
        for patch in (dict(action="rollback"), dict(action="hold"), dict(extra=True),
                      dict(current=None), dict(proposal=[0, 8]), dict(proposal=[0, 0]),
                      dict(current=[-1, 1]), dict(current=[True, 3]), dict(current=(0, 1)),
                      dict(previous=[]), dict(truth=[0] * 7), dict(truth=[True] * 8),
                      dict(truth=[0.0] * 8), dict(truth=[2] * 8)):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                describe([[r | patch]])


if __name__ == "__main__":
    unittest.main()
