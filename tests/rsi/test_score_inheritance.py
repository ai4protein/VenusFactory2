"""Synthetic grids for the inheritance study. No study data or model clients."""
from copy import deepcopy
from math import pi, sqrt
import unittest

from scripts.evidence_lab import score_inheritance as scoring


def tables(n=30):
    levels = {
        "primary": {
            "active": [20, 19, 12, 8, 6, 4], "frozen": [20, 19, 17, 14, 12, 8],
            "state": [20, 19, 16, 12, 5, 1], "empirical": [20, 19, 11, 9, 6, 6], "zero": [20]*6,
        },
        "direct": {
            "active": [20, 15, 12, 10, 9, 5], "frozen": [20, 15, 13, 12, 9, 7],
            "state": [20, 15, 11, 10, 8, 4], "empirical": [20, 10, 10, 8, 8, 8], "zero": [20]*6,
        },
        "adaptation": {
            "active": [0, -3, 1, 2, 5, 9], "frozen": [0, -1, -1, -1, 2, 2],
            "state": [0, -2, 5, 6, 7, 12], "empirical": [0]*6, "zero": [0]*6,
        },
        "unadapted": {k: [30, 16, 16, 10, 10, 9] for k in scoring.ARMS},
    }
    return {metric: {f"{i}-{name}": [[x]*n for x in values]
                     for i in range(1, 7) for name, values in profiles.items()}
            for metric, profiles in levels.items()}


class Inheritance(unittest.TestCase):
    def test_twelve_signed_contrasts(self):
        source = tables()
        original = deepcopy(source)
        result = scoring.score(source)
        self.assertEqual(source, original)
        expected = dict(primary_frozen=4, primary_state=-3, primary_empirical=2, primary_zero=16,
                        direct_frozen=2, direct_state=-1, direct_empirical=3, direct_zero=15,
                        direct_g1=10, adaptation_frozen=9, adaptation_state=-2, adaptation_g1=12)
        self.assertEqual(list(result["contrasts"]), list(expected))
        self.assertEqual(result["panel"]["comparisons"], 12)
        for k, pp in expected.items():
            v = result["contrasts"][k]
            self.assertEqual(v["pp"], pp, k)
            self.assertEqual(v["adjusted"], [pp, pp])
            self.assertEqual(v["se"], 0)
            self.assertEqual(v["paired"]["wins" if pp > 0 else "losses"], 180)
        self.assertIn(["primary_empirical", "direct_frozen"], result["coincident_contrasts"])

    def test_trajectories_and_directions(self):
        active = scoring.score(tables())["arms"]["active"]
        for metric, early, late in (("primary", 11, 4), ("direct", 5, 5),
                                    ("adaptation", 5, 7), ("unadapted", 6, 1)):
            row = active[metric]
            self.assertEqual(row["early_gain_pp"], early)
            self.assertEqual(row["late_gain_pp"], late)
            self.assertEqual(row["acceleration_pp"], late-early)
            self.assertEqual(row["g1_to_g5_pp"], early+late)
            self.assertEqual(sum(row["adjacent_gain_pp"]), row["g0_to_g5_pp"])
            self.assertEqual(len(row["by_chain"]), 6)
        self.assertEqual(active["adaptation"]["trajectory"], [0, -3, 1, 2, 5, 9])
        self.assertEqual(active["adaptation"]["adjacent_gain_pp"], [-3, 4, 1, 3, 4])

    def test_chain_and_pair_uncertainty(self):
        source = tables()
        for c in range(1, 7):
            source["primary"][f"{c}-active"][5] = [40]*30
            source["primary"][f"{c}-frozen"][5] = [40+c+j-18 for j in range(30)]
        result = scoring.score(source)
        v = result["contrasts"]["primary_frozen"]
        self.assertEqual(v["by_chain"], [c-3.5 for c in range(1, 7)])
        self.assertEqual(v["by_pair"], [j-14.5 for j in range(30)])
        self.assertEqual(v["paired"], dict(wins=87, losses=87, ties=6))
        self.assertAlmostEqual(v["chain_se"], sqrt(7/12))
        self.assertAlmostEqual(v["pair_se"], sqrt(31/12))
        self.assertAlmostEqual(v["se"], sqrt(38/12))
        self.assertEqual(v["leave_chain"], [-.5, .5])
        self.assertEqual(v["leave_pair"], [-.5, .5])
        self.assertAlmostEqual(v["adjusted"][1], scoring.CRITICAL*sqrt(38/12))
        self.assertAlmostEqual(v["adjusted"][0], -v["adjusted"][1])

    def test_double_difference_uses_paired_g1(self):
        source = tables(31)
        source["adaptation"]["4-state"][1][13] += 1
        source["adaptation"]["4-state"][5][13] += 3
        result = scoring.score(source)
        v = result["contrasts"]["adaptation_state"]
        self.assertEqual(result["panel"]["pairs"], 31)
        self.assertAlmostEqual(v["pp"], -2-2/(31*6))
        self.assertAlmostEqual(v["by_pair"][13], -2-2/6)
        self.assertAlmostEqual(v["by_chain"][3], -2-2/31)
        self.assertEqual(v["leave_pair"][1], -2)
        self.assertEqual(v["leave_chain"][1], -2)

    def test_critical_value_by_quadrature(self):
        # Integrate the original t(5) density independently of the inverse.
        panel = scoring.score(tables())["panel"]
        self.assertEqual(panel["df"], 5)
        self.assertEqual(panel["familywise_alpha"], .05)
        h = panel["critical_t"]/4096
        total = 0.
        for i in range(4097):
            weight = 1 if i in (0, 4096) else 4 if i % 2 else 2
            total += weight*8/(3*pi*sqrt(5))*(1+(i*h)**2/5)**-3
        self.assertAlmostEqual(.5-h*total/3, .05/24, places=12)

    def test_identical_controls_and_all_ties(self):
        source = tables()
        for metric in source.values():
            for key in metric:
                metric[key] = [[0]*30 for _ in range(6)]
        result = scoring.score(source)
        self.assertEqual(len(result["coincident_contrasts"]), 66)
        for v in result["contrasts"].values():
            self.assertEqual(v["paired"]["ties"], 180)
            self.assertEqual(v["leave_pair"], [0, 0])
            self.assertEqual(v["leave_chain"], [0, 0])
            self.assertEqual(v["adjusted"], [0, 0])

    def test_misalignment_and_missing_tables(self):
        with self.assertRaisesRegex(ValueError, "30"):
            scoring.score(tables(29))
        for mutate in (lambda data: data.pop("unadapted"),
                       lambda data: data["direct"].pop("6-zero"),
                       lambda data: data["primary"]["1-state"].pop(),
                       lambda data: data["adaptation"]["5-empirical"][3].append(0)):
            data = tables()
            mutate(data)
            with self.assertRaises(ValueError):
                scoring.score(data)

    def test_finite_bounds(self):
        for metric, value in (("primary", -1), ("unadapted", True), ("direct", 101),
                              ("adaptation", -101), ("adaptation", float("nan")),
                              ("primary", float("inf"))):
            data = tables()
            data[metric]["3-active"][3][17] = value
            with self.subTest(metric=metric, value=value), self.assertRaisesRegex(ValueError, "Invalid"):
                scoring.score(data)


if __name__ == "__main__":
    unittest.main()
