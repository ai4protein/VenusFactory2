from copy import deepcopy
from math import atan, pi, sin, sqrt
from unittest import TestCase

from scripts.evidence_lab import direct_statistics as ds


def panel(n, methods):
    table = {name: {key: [[1.]*n for _ in range(6)] for key in ds.PATHS}
             for name in set(("learn", "fixed", "state", "reset", *(v[0] for v in methods.values())))}
    for name in ("learn", "common_learn"):
        if name in table:
            for key in ds.PATHS:
                table[name][key][5] = [.5]*n
    return table


def fixture():
    return dict(losses=panel(62, ds.RANKING), supervisor=panel(20, ds.SUPERVISOR),
                support=dict(groups=62, triples=20, remainder=2, positive=15, negative=12,
                             supervisor_positive=13, supervisor_negative=10))


class PlannedComparisons(TestCase):
    def test_critical_value(self):
        x = atan(ds.CRITICAL/sqrt(5))
        cdf = .5+(3*x/8+sin(2*x)/4+sin(4*x)/32)*8/(3*pi)
        self.assertAlmostEqual((1-cdf)*2*30, .05, places=10)

    def test_paired_direction_and_conjunction(self):
        value = fixture()
        first = ds.evaluate(value)
        self.assertTrue(all(first["criteria"].values()))
        self.assertEqual(len(first["ranking"]["contrasts"])+len(first["supervisor"]["contrasts"]), 15)
        self.assertEqual(first["ranking"]["contrasts"]["common_g1"]["adjusted"], [.5, .5])
        value["support"]["supervisor_positive"] = 9
        other = ds.evaluate(value)
        self.assertFalse(any(ds.joint({"2022": first, "2023": other}).values()))
        with self.assertRaises(ValueError):
            ds.joint({"2023": first})

    def test_no_gain_over_strong_control(self):
        value = fixture()
        value["losses"]["prior4"] = deepcopy(value["losses"]["learn"])
        decision = ds.evaluate(value)["criteria"]
        self.assertTrue(decision["support"])
        self.assertFalse(decision["useful"])

    def test_deterioration_between_checkpoints(self):
        value = fixture()
        for k in ds.PATHS:
            value["supervisor"]["learn"][k][3] = [1.1]*20
        decision = ds.evaluate(value)["criteria"]
        self.assertTrue(decision["useful"])
        self.assertFalse(decision["sustained"])

    def test_incomplete_or_unequal_histories(self):
        v = fixture()
        v["supervisor"]["reset"]["1"][1][2] = .7
        with self.assertRaises(ValueError):
            ds.evaluate(v)
        v = fixture()
        v["losses"]["learn"]["1"][3].pop()
        with self.assertRaises(ValueError):
            ds.evaluate(v)
