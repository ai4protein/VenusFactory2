"""Synthetic-only tests for the numerical interval audit."""
from copy import deepcopy
from fractions import Fraction
import json
from math import pi, sqrt
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.evidence_lab import check_trial_intervals as audit


def tables():
    primary, direct = {}, {}
    for arm_index, arm in enumerate(audit.ARMS):
        for c in range(1, 7):
            tag = f"{c}-{arm}"
            for index, table in enumerate((primary, direct)):
                path = []
                for g in range(6):
                    modifier = 0 if g <= 1 else (arm_index+index)*(g+c)
                    path.append([((41*j+c+modifier)*37 % 301)/17 for j in range(7)])
                table[tag] = path
    primary["4-empirical"] = deepcopy(primary["4-state"])
    return primary, direct


def synthetic_archive(root):
    # Use the study scorer only to produce an independent synthetic fixture.
    from scripts.evidence_lab import score_trial_learning as scorer

    def columns(table):
        return {(a, c): table[f"{c}-{a}"] for a in audit.ARMS for c in range(1, 7)}

    primary, direct = tables()
    for c in range(1, 7):
        primary[f"{c}-empirical"] = deepcopy(primary[f"{c}-zero"])
    stats = scorer.score(columns(primary), columns(direct))
    data = dict(primary=primary, direct=direct, statistics=stats)
    target = root/audit.STUDY/"results.json"
    target.parent.mkdir(parents=True)
    target.write_text(json.dumps(data), encoding="utf8")
    return target, data


class TrialIntervals(unittest.TestCase):
    def test_critical_by_density_quadrature(self):
        # Direct Simpson integration of the t(5) density from zero to t.
        critical = audit.critical_t()
        n = 4096
        step = critical/n
        integral = 0.
        for i in range(n+1):
            weight = 1 if i in (0, n) else 4 if i % 2 else 2
            x = step*i
            integral += weight*8/(3*pi*sqrt(5))*(1+x*x/5)**-3
        upper = 0.5-step*integral/3
        self.assertAlmostEqual(upper, .05/(2*8), places=12)

    def test_exact_margins(self):
        matrix = [[1+2*i, 2+2*i] for i in range(6)]
        values = audit.estimate(matrix, 2.)
        self.assertEqual(values["pp"], 6.5)
        self.assertEqual(values["by_topic"], [6., 7.])
        self.assertEqual(values["leave_chain"], [5.5, 7.5])
        self.assertEqual(values["leave_topic"], [6., 7.])
        self.assertAlmostEqual(values["chain_se"], sqrt(14/6))
        self.assertAlmostEqual(values["topic_se"], .5)
        self.assertAlmostEqual(values["se"], sqrt(31/12))
        self.assertAlmostEqual(values["adjusted"][0], 6.5-2*sqrt(31/12))
        self.assertAlmostEqual(values["adjusted"][1], 6.5+2*sqrt(31/12))

    def test_ties_and_zero_marginal_variances(self):
        matrix = [[1, -1, 0], [-1, 1, 0]]*3
        values = audit.estimate(matrix, audit.critical_t())
        self.assertEqual(values["adjusted"], [0., 0.])
        self.assertEqual(values["paired"], dict(wins=6, losses=6, ties=6))
        self.assertEqual(values["leave_topic"], [0., 0.])
        self.assertEqual(values["leave_chain"], [0., 0.])
        self.assertEqual(audit.margin([Fraction(2), Fraction(4)])[0], 1)

    def test_early_late_acceleration(self):
        primary, direct = tables()
        for c in range(1, 7):
            for arm in audit.ARMS:
                points = [15, 10, 9, 6, 6, 5] if arm == "record" else [15, 10, 7, 7, 4, 2]
                primary[f"{c}-{arm}"] = [[x]*7 for x in points]
        result = audit.calculate(primary, direct)
        path = result["arms"]["record"]["primary"]
        self.assertEqual(path["early_gain_pp"], 4)
        self.assertEqual(path["late_gain_pp"], 1)
        self.assertEqual(path["acceleration_pp"], -3)
        self.assertEqual(result["contrasts"]["accel_shuffled"]["pp"], -5)
        self.assertEqual(result["contrasts"]["end_state"]["pp"], -3)
        self.assertEqual(result["contrasts"]["end_g1"]["pp"], 5)
        self.assertIn(["end_state", "end_empirical"], result["coincident_contrasts"])

    def test_alignment(self):
        primary, direct = tables()
        for invalid in (True, -1, float("nan"), 101):
            bad = deepcopy(primary)
            bad["1-record"][5][3] = invalid
            with self.assertRaisesRegex(ValueError, "invalid loss"):
                audit.calculate(bad, direct)
        bad = deepcopy(primary)
        bad["1-record"][5].pop()
        with self.assertRaisesRegex(ValueError, "group count"):
            audit.calculate(bad, direct)
        direct["2-shuffled"][1][0] += .1
        with self.assertRaisesRegex(ValueError, "Unpaired"):
            audit.calculate(primary, direct)

    def test_synthetic_archive(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            target, original = synthetic_archive(root)
            report = audit.verify(root)
            self.assertEqual(report["verified_intervals"], 8)
            self.assertEqual(report["panel"]["topics"], 7)
            self.assertLess(report["max_abs_error"], 1e-10)
            self.assertIn(["end_empirical", "end_zero"], report["coincident_contrasts"])
            for keys in (("panel", "critical_t"), ("contrasts", "end_state", "adjusted", 0),
                         ("contrasts", "end_g1", "chain_se"), ("contrasts", "direct_zero", "topic_se"),
                         ("contrasts", "accel_shuffled", "leave_chain", 0),
                         ("contrasts", "accel_state", "leave_topic", 1),
                         ("arms", "state", "direct", "early_gain_pp"),
                         ("arms", "record", "primary", "late_gain_pp")):
                data = deepcopy(original)
                obj = data["statistics"]
                for key in keys[:-1]:
                    obj = obj[key]
                obj[keys[-1]] += .01
                target.write_text(json.dumps(data), encoding="utf8")
                with self.subTest(keys=keys), self.assertRaisesRegex(ValueError, "differs"):
                    audit.verify(root)


if __name__ == "__main__":
    unittest.main()
