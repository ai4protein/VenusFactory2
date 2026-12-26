"""Synthetic target-specific support, feasible regret and joint path deletion."""
from collections import Counter
from copy import deepcopy
import json
import unittest

from scripts.evidence_lab import direct_sensitivity as diagnostic, direct_transfer as transfer


def group(n):
    """Mean earned signal rounds to +49, -97 or -21 for 7, -14 or -3."""
    sign = 1000 if n > 0 else -1000
    return Counter({(0, 0, sign, sign): abs(n), (0, 0, 0, 0): 144-abs(n)})


def fixture():
    refuse = dict(rule=[0, 0, 0, 100, 0, -1, 0])
    try_keep = dict(rule=[0, -1, 0, 100, 0, -1, 0])
    reject, rollback, accept = [100, 0, 0], [0, 0, 0], [0, 100, 0]
    checkpoints, offers = {}, {}
    for path in range(1, 7):
        offers[str(path)] = []
        for arm in ("learn", "reset", "fixed", "state"):
            series = [[0, 50, 0], reject, accept, reject, rollback, accept]
            if arm != "learn":
                series = [reject if arm == "reset" else rollback]*6
            checkpoints[f"{path}-{arm}"] = [dict(judge=j) for j in series]
            for g in range(2, 6):
                offers[str(path)].append(dict(path=path, arm=arm, generation=g,
                                              action="reject" if path == 1 else "failed",
                                              parent=refuse, challenger=try_keep if path == 1 else refuse))
    groups = [group(n) for n in (7, -14, 7, 7, -14, -3, 7)]
    return dict(checkpoints=checkpoints, offers=offers, controls={}), groups


def reference(fits, groups):
    _, banks = transfer._donors(fits, groups)
    return dict(supervisor=transfer._evaluate(fits, banks, True)[0])


class DirectSensitivity(unittest.TestCase):
    def test_support_excludes_own_path_and_incomplete_remainder(self):
        fits, groups = fixture()
        original = reference(fits, groups)
        saved = deepcopy((fits, groups, original))
        result = diagnostic.analyse(fits, groups, original)
        self.assertEqual(saved, (fits, groups, original))
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)
        self.assertTrue(result["primary_verified"])
        self.assertEqual((result["triples"], result["remainder"]), (2, 1))
        self.assertEqual(result["support"]["1"]["positive"], 0)
        self.assertEqual(result["support"]["1"]["negative"], 0)
        for path in "23456":
            counts = result["support"][path]
            self.assertEqual((counts["positive"], counts["negative"]), (1, 1))
            self.assertEqual(counts["positive_counts"], [16, 0])
            self.assertEqual(counts["negative_counts"], [0, 16])
        extended = diagnostic.analyse(fits, groups[:6]*10)
        self.assertTrue(extended["support"]["2"]["at_least_ten_each"])
        self.assertFalse(extended["support"]["1"]["at_least_ten_each"])
        self.assertEqual(result["paths"]["1"]["generations"]["g5"]["ties"], 160)

    def test_corrections_can_conflict_with_feasible_two_period_regret(self):
        result = diagnostic.analyse(*fixture())
        path = result["paths"]["2"]
        g1, g2, g3, g4, g5 = path["generations"].values()
        self.assertEqual(g1["false_reject"], 16)
        self.assertEqual(g2["false_accept"], 16)
        self.assertEqual(g4["false_rollback"], 16)
        self.assertEqual(g1, g3)
        self.assertEqual(g2, g5)
        # B=-97. Both B+C=-48 and B+C=-118 are inferior to refusal.
        self.assertEqual(g1["regret"], 0)
        self.assertEqual(g1["primary"], 16*49)
        self.assertEqual(g2["regret"], 16*(48+118))
        self.assertEqual(g2["regret_pp"], 16*(48+118)/(160*200))
        self.assertEqual(g4["regret"], 32*97)
        self.assertEqual(g4["regret_positive"], 32)
        forward = path["transitions"]["g1_to_g2"]
        self.assertEqual((forward["corrected"], forward["corrected_cost_up"]), (16, 16))
        self.assertEqual(forward["introduced_cost_down"], 0)
        self.assertEqual(path["transitions"]["g2_to_g3"]["introduced_cost_down"], 16)
        swap = path["transitions"]["g3_to_g4"]
        self.assertEqual((swap["error_swapped"], swap["corrected"], swap["introduced"]), (16, 0, 0))
        self.assertEqual(path["transitions"]["g1_to_g5"], forward)
        self.assertEqual(result["pooled"]["transitions"]["g1_to_g5"]["corrected_cost_up"], 80)

    def test_joint_deletion_removes_donor_and_target_with_balanced_means(self):
        fits, groups = fixture()
        result = diagnostic.analyse(fits, groups)
        full = result["full"]
        self.assertEqual((full["opportunities"], full["targets"], full["offers_per_triple"]), (960, 6, 80))
        self.assertEqual(full["mean_gain_pp"], dict(g0=14/1200, g1=-83/1200,
                                                    reset=-83/1200, state=14/1200, all=0))
        deleted = result["joint_deletion"]
        self.assertEqual(set(deleted), set("123456"))
        self.assertEqual(set(deleted["1"]["by_path"]), set("23456"))
        self.assertTrue(all(v == 0 for v in deleted["1"]["mean_gain_pp"].values()))
        for path in "23456":
            row = deleted[path]
            self.assertEqual((row["opportunities"], row["targets"], row["offers_per_triple"]), (640, 5, 64))
            self.assertNotIn(path, row["by_path"])
            self.assertEqual(row["mean_gain_pp"]["g1"], -83/1000)
            self.assertEqual(row["mean_gain_pp"]["g0"], 14/1000)
        self.assertEqual(result["ranges"]["g1"], [-83/1000, 0])
        self.assertEqual(result["ranges"]["g0"], [0, 14/1000])

    def test_prior_weighted_rules_and_rounding_agree_with_locked_scorer(self):
        fits, _ = fixture()
        groups = [Counter({(-200, 1000, 1000, -1000): 51, (300, 0, -1000, 1000): 54,
                           (0, 0, i*1000, 0): 39}) for i in (-1, 1, 2)]
        for row in fits["offers"]["1"]:
            row["challenger"] = dict(rule=[400, 0, 500, 35, 100, -25, 300])
        original = reference(fits, groups)
        self.assertTrue(diagnostic.analyse(fits, groups, original)["primary_verified"])
        original["supervisor"]["learn"]["6"][3][0] += 0.001
        with self.assertRaisesRegex(ValueError, "mismatch"):
            diagnostic.analyse(fits, groups, original)

    def test_invalid_inputs_cannot_change_denominators(self):
        fits, groups = fixture()
        for bad in (groups[:2], groups[:-1]+[Counter({(0, 0, 0, 0): 143})]):
            with self.assertRaises(ValueError):
                diagnostic.analyse(fits, bad)
        for field, value in (("generation", 3), ("path", 2), ("action", "failed")):
            altered = deepcopy(fits)
            altered["offers"]["1"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                diagnostic.analyse(altered, groups)
        fits["offers"]["3"].pop()
        with self.assertRaisesRegex(ValueError, "Incomplete donor"):
            diagnostic.analyse(fits, groups)


if __name__ == "__main__":
    unittest.main()
