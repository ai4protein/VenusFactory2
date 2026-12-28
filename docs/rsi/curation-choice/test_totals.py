"""Synthetic hand calculations for the three-way audit totals."""

from copy import deepcopy
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import unittest


_spec = spec_from_file_location("_local_totals", Path(__file__).with_name("check_totals.py"))
_module = module_from_spec(_spec)
_spec.loader.exec_module(_module)
check = _module.check


def _episode(row):
    return [[900, 100, 200, 1]] * 4 + [row] * 8


def _single(action):
    counts = dict(decisions=3, hold=0, adopt=0, revert=0, suboptimal=0,
                  harm_adopt=0, harm_revert=0, miss_adopt=0, miss_revert=0)
    counts[action] = 3
    profile = dict(loss=0, regret=0, read=0, hold=0, adopt=0, revert=0,
                   suboptimal=0, harm_adopt=0, harm_revert=0, miss_adopt=0,
                   miss_revert=0, raw=counts)
    profile[action] = 1
    return profile


class TestTotals(unittest.TestCase):
    def test_equal_groups_not_equal_episodes(self):
        # Audit losses in scaled units are (250, 1000, 0) then (1000, 0, 250).
        # The small group splits the three votes. The large group always holds.
        groups = [[_episode([500, 1000, 0, 0])], [_episode([1000, 0, 500, 0])] * 3]
        actions = {"mix": ["0000", "1000", "2000"], "old": ["2222"] * 3}
        mixed = dict(loss=708.333333333, read=0, regret=708.333333333,
                     harm_adopt=125, harm_revert=0, miss_adopt=500,
                     miss_revert=583.333333333, suboptimal=0.833333333,
                     hold=0.666666667, adopt=0.166666667, revert=0.166666667,
                     raw=dict(decisions=12, hold=10, adopt=1, revert=1, suboptimal=11,
                              harm_adopt=1, harm_revert=0, miss_adopt=9, miss_revert=11))
        old = _single("revert")
        old.update(loss=125, regret=125, suboptimal=0.5, miss_adopt=125, note="extra")
        old["raw"].update(decisions=12, revert=12, suboptimal=9, miss_adopt=9, other=2)
        profiles = {"mix": mixed, "old": old}
        self.assertTrue(check(groups, actions, profiles))
        for key in ("loss", "miss_revert", "suboptimal", "hold", "read"):
            wrong = deepcopy(profiles)
            wrong["mix"][key] += 0.000000001
            with self.assertRaisesRegex(ValueError, key):
                check(groups, actions, wrong)
        wrong = deepcopy(profiles)
        wrong["old"]["raw"]["miss_adopt"] -= 1
        with self.assertRaisesRegex(ValueError, "miss_adopt"):
            check(groups, actions, wrong)

    def test_round_before_subtracting_and_allow_overlapping_misses(self):
        # 4/8 rounds up to 1. Both unchosen versions share the optimum.
        ep = _episode([0, 0, 0, 0])
        ep[4] = [2, 0, 0, 0]
        profile = _single("hold")
        profile.update(loss=0.001, regret=0.001, suboptimal=1,
                       miss_adopt=0.001, miss_revert=0.001)
        profile["raw"].update(suboptimal=3, miss_adopt=3, miss_revert=3)
        self.assertTrue(check([[ep]], {"v": ["0"] * 3}, {"v": profile}))
        # 9/8 and 4/8 round to the same loss, even though their raw difference
        # would round to 1. A harmful return need not miss a better adoption.
        ep[4] = [0, 2, 3, 0]
        profile = _single("revert")
        profile.update(loss=0.001, regret=0.001, suboptimal=1, harm_revert=0.001)
        profile["raw"].update(suboptimal=3, harm_revert=3)
        self.assertTrue(check([[ep]], {"v": ["2"] * 3}, {"v": profile}))

    def test_audit_only_and_tied_reading_order(self):
        ep = _episode([500, 500, 500, 0])
        ep[4] = ep[5] = [500, 500, 500, 1]
        profile = _single("adopt")
        profile.update(loss=250, read=2)
        profile["raw"].update(decisions=6, adopt=6)
        self.assertTrue(check([[ep, ep]], {"x": ["11"] * 3}, {"x": profile}))
        ep[4], ep[6] = ep[6], ep[4]
        profile["read"] = 1
        self.assertTrue(check([[ep, ep]], {"x": ["11"] * 3}, {"x": profile}))

    def test_bad_actions_and_groups(self):
        ep = _episode([0, 0, 0, 0])
        for lines in (["0"] * 2, ["3"] * 3, ["0", "0", "00"], "000"):
            with self.assertRaises(ValueError):
                check([[ep]], {"x": lines}, {"x": _single("hold")})
        for group in ([], [ep] * 4, [ep[:-1]], [ep[:-1] + [[1, 2, 3, 2]]]):
            with self.assertRaises(ValueError):
                check([group], {"x": ["0"] * 3}, {"x": _single("hold")})


if __name__ == "__main__":
    unittest.main()
