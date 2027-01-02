"""Demand matched changes, temporal persistence and adequate opportunities."""
from collections import Counter
from copy import deepcopy
from unittest import TestCase

import numpy as np

from source import SUBJECTS
import alert_aggregate as tables
import alert_contrasts as plan
import alert_intervals as ci
import alert_recompute as audit


def series():
    """Numerical design with unequal monthly totals, deliberately missing months."""
    result = {}
    for field, key in enumerate(SUBJECTS):
        values = []
        for month in range(30):
            page = tables.empty()
            n = 0 if (month+field) % 7 == 0 else 7 + (month+field) % 10
            page["fixed"].update(n=n, keep=102040*n)
            for tag in tables.CASES:
                b, a, g = tables.routing.decode(tag)
                adjustment = 177*len(a) - 150*month
                level = 150000 + 199*b - 1178*g + adjustment
                page[tag].update(n=n, A=(100*g+month*b)*n, D=level*n, C=(level+100*g+month*b)*n,
                                 T=(-30*g+b*month)*n, J=(level+11*b*month)*n, E=(level-160)*n)
            values.append((page, None))
        result[key] = values
    return result


class Criteria(TestCase):
    def test_evidence_is_conjunctive(self):
        tests = plan.contrasts()
        counts = Counter(k.family for k in tests)
        self.assertEqual((counts["RQ3"], counts["RQ4"], counts["succession"]), (33, 14, 19))
        values = {c.name: dict(point=0.002, low=0.001) for c in tests}
        page = tables.empty()
        initial = page[tables.case(0, "matched", 1)]
        for kind in ("better", "worse"):
            initial["J_"+kind+"_install"] = 20
            initial["J_"+kind+"_return"] = 19
        result = plan.evidence(tests, page, values)
        self.assertTrue(result["RQ3"]["supported"] and result["RQ4"]["supported"])
        self.assertTrue(result["error_miss_install"]["supported"])
        self.assertFalse(result["error_harm_return"]["supported"])
        for key, low in (("T_G5_G3", 0), ("C_G1_minus_G5", -0.002), ("J_step_2", -0.002)):
            values[key]["low"] = low
        values["A_G5_ordinary"]["point"] = 0.00199
        changed = plan.evidence(tests, page, values)
        self.assertEqual(changed["RQ3"]["passed"], 30)
        self.assertEqual(changed["RQ4"]["passed"], 13)

    def test_losses_and_gains_have_different_signs(self):
        choices = {c.name: c for c in plan.contrasts()}
        one = tables.empty()
        one[tables.case(4, "matched", 1)].update(A=1600, D=55000, J=3000)
        one[tables.case(4, "matched", 5)].update(A=3000, D=51000, J=9000)
        self.assertEqual(choices["A_G5_G1"].sums(one, 4), 1400)
        self.assertEqual(choices["D_G5_G1"].sums(one, 4), 4000)
        self.assertEqual(choices["J_G5_G1"].sums(one, 4), -6000)
        self.assertEqual(choices["J_against_keep"].sums(one, 4), -9000)

    def test_circular_sample_wrap_and_shared_draws(self):
        a, _ = ci.schedule(50, False)
        b, periods = ci.schedule(50, True)
        self.assertFalse(np.array_equal(a, b))
        self.assertTrue(np.all(periods[:, 2::3] == (periods[:, 0::3]+2) % 30))
        self.assertTrue(np.any(periods[:, 0::3] == 29))
        self.assertRaises(ValueError, ci.schedule, -1, False)

    def test_two_independent_distributions_in_both_subjects(self):
        rows = series()
        actual, counts = ci.estimates(rows, count=111)
        checked = audit.check(rows, actual, counts)
        self.assertEqual(checked, 4*(len(plan.contrasts())+15))
        row = actual[SUBJECTS[0]]["A_G5_G1"]
        self.assertAlmostEqual(row["point"], 0.0004)
        self.assertEqual(row["blocks_better"], 9)
        self.assertAlmostEqual(row["circular_low"], row["point"])
        with self.assertRaises(ValueError):
            broken = deepcopy(actual)
            broken[SUBJECTS[1]]["E_G5_G1"]["low"] += 0.01
            audit.check(rows, broken, counts)

    def test_missing_cohorts_removed_jointly(self):
        fake = {s: (np.zeros(30, dtype=np.int64), None) for s in SUBJECTS}
        fake[SUBJECTS[0]][0][0] = 1
        fake[SUBJECTS[1]][0][-1] = 1
        b, m, discarded = ci.draws(200, False, fake)
        self.assertGreater(discarded, 0)
        self.assertEqual(len(b), 200-discarded)
        self.assertTrue(np.all(m[:, 0] > 0) and np.all(m[:, -1] > 0))
