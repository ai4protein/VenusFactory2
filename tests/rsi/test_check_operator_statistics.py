"""Synthetic cross-validation of the independent statistics checker."""
from copy import deepcopy
import json
import math
import unittest

from scripts.evidence_lab import check_operator_statistics as check, operator_transfer as primary


def panel(n=200):
    # Every raw loss is a multiple of 1/16 pp. Balanced nonzero path and
    # document effects make both standard errors analytically tractable.
    levels = {name: {} for name in primary.METHODS}
    for j in range(12):
        path = str(j+1)
        for k, v in dict(empty=20, empirical=18, prior4=17, all=22, none=23).items():
            levels[k][path] = [[v]*n for _ in range(6)]
        for k in ("aligned", "shuffled", "reject", "accept", "rollback", "install"):
            levels[k][path] = []
        for g in range(6):
            origin = (20, 16, 15, 14, 13, 12)[g]
            values = [origin+((1 if j < 6 else -1)+(1 if i % 2 else -1))/16 if g == 5
                      else origin for i in range(n)]
            levels["aligned"][path].append(values)
            for k in ("reject", "accept", "rollback"):
                levels[k][path].append([v+g/8 for v in values])
            levels["shuffled"][path].append([v+3*g/8 for v in values])
            levels["install"][path].append([v+int(g >= 2) for v in values])
    counts = {k+"_"+s: min(20, n) for k in ("reject", "accept", "rollback") for s in ("positive", "negative")}
    info = dict(groups=n, opportunities=80*n, sign_groups=counts, perfect_switch_floor_pp=8.,
                positive_capacity_pp=dict(reject=4., accept=4., rollback=4.))
    return levels, info


def replay(levels, info):
    return check.verify(levels, info, primary.analyse(levels, info))


class OperatorStatistics(unittest.TestCase):
    def test_exact_moments_deletions_critical_and_conjunction(self):
        data = panel()
        result = replay(*data)
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)
        self.assertEqual((result["losses"], result["deletion_estimates"]), (158400, 2544))
        self.assertAlmostEqual(result["critical_t11"], 3.60044671441335, places=11)
        self.assertAlmostEqual(result["critical_t11"], primary.CRITICAL, places=11)
        self.assertEqual((result["decision"], result["comparisons"]), ("ACCEPT", 12))
        estimates = result["contrasts"]
        self.assertEqual(estimates["gain_g1"]["pp"], 1.5)
        self.assertEqual(estimates["gain_g3"]["pp"], .75)
        self.assertEqual(estimates["reject"]["pp"], .625)
        c = estimates["g1"]
        self.assertEqual(c["pp"], 4)
        self.assertAlmostEqual(c["path_se"], 1/(16*math.sqrt(11)))
        self.assertAlmostEqual(c["group_se"], 1/(16*math.sqrt(199)))
        self.assertEqual(c["leave_path_range_pp"], [4-1/176, 4+1/176])
        self.assertEqual(c["leave_group_range_pp"], [4-1/(16*199), 4+1/(16*199)])
        self.assertEqual((c["positive_paths"], c["nonzero_paths"]), (12, 12))

    def test_cancellation_is_not_counted_as_nonzero_path_effect(self):
        levels, info = panel()
        for j in range(1, 13):
            last = levels["aligned"][str(j)][5]
            levels["install"][str(j)][5] = [
                v+((1 if i % 2 else -1) if j <= 5 else 0) for i, v in enumerate(last)]
        result = replay(levels, info)
        contrast = result["contrasts"]["install"]
        self.assertEqual((contrast["nonzero_paths"], contrast["any_difference_paths"]), (0, 5))
        self.assertEqual(contrast["decision"], "REJECT")
        self.assertFalse(result["criteria"]["useful"])

    def test_strict_point_margin_and_support_gates(self):
        levels, info = panel()
        for path in levels["install"]:
            levels["install"][path][5] = [v+.01 for v in levels["aligned"][path][5]]
        self.assertEqual(replay(levels, info)["contrasts"]["install"]["decision"], "REJECT")
        for change in ("too_few_groups", "too_little_support"):
            levels, info = panel(198 if change == "too_few_groups" else 200)
            if change == "too_little_support":
                info["sign_groups"]["accept_negative"] = 19
            result = replay(levels, info)
            self.assertTrue(all(e["decision"] == "ACCEPT" for e in result["contrasts"].values()))
            self.assertEqual(result["decision"], "REJECT")
            self.assertFalse(result["criteria"]["support"])

    def test_temporary_deterioration_blocks_sustained_claim(self):
        for loss_up in (True, False):
            levels, info = panel()
            for p in levels["aligned"]:
                if loss_up:
                    for k in ("aligned", "accept", "reject", "rollback", "shuffled"):
                        levels[k][p][2] = [v+2 for v in levels[k][p][2]]
                else:
                    for k in ("accept", "reject", "rollback", "shuffled"):
                        levels[k][p][2] = list(levels["aligned"][p][2])
            result = replay(levels, info)
            self.assertTrue(result["criteria"]["all_actions"])
            self.assertFalse(result["criteria"]["sustained"])
            self.assertEqual(result["loss_increases" if loss_up else "advantage_decreases"], [2])

    def test_tampered_comparisons_and_conclusions(self):
        levels, info = panel(20)
        pristine = primary.analyse(levels, info)
        for field in ("pp", "adjusted", "by_path", "by_group", "path_se", "group_se",
                      "leave_path", "leave_group"):
            summary = deepcopy(pristine)
            estimate = summary["contrasts"]["gain_g3"]
            if isinstance(estimate[field], list):
                estimate[field][-1] += .00001
            else:
                estimate[field] += .00001
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "gain_g3"):
                check.verify(levels, info, summary)
        for field in ("means", "alignment", "criteria"):
            summary = deepcopy(pristine)
            if field == "means":
                summary["means"]["all"][2] += .1
            elif field == "criteria":
                summary["criteria"]["support"] = True
            else:
                summary["alignment"][4] += .1
            with self.subTest(field=field), self.assertRaises(ValueError):
                check.verify(levels, info, summary)

    def test_malformed_inputs_and_nonadditive_channels(self):
        levels, info = panel(20)
        summary = primary.analyse(levels, info)
        for method, index, replacement in (("none", 1, 3), ("shuffled", 0, 0), ("accept", 3, True),
                                           ("aligned", 4, 12.123456), ("all", 3, float("nan"))):
            changed = deepcopy(levels)
            changed[method]["12"][index][0] = replacement
            with self.subTest(method=method), self.assertRaises(ValueError):
                check.verify(changed, info, summary)
        for changed in (dict(info, opportunities=1), dict(info, perfect_switch_floor_pp=9.),
                        dict(info, sign_groups=dict(info["sign_groups"], reject_positive=21))):
            with self.assertRaises(ValueError):
                check.verify(levels, changed, summary)
        levels["accept"]["12"][1][0] += .125
        levels["accept"]["12"][1][1] -= .125
        with self.assertRaisesRegex(ValueError, "Nonadditive"):
            check.verify(levels, info, summary)


if __name__ == "__main__":
    unittest.main()
