"""Synthetic hand references for the standard-library panel verifier."""
from copy import deepcopy
from fractions import Fraction as Q
import json
from math import exp, log
import unittest

import check_panel


def beta(**weights):
    x = [0.]*15
    for k, value in weights.items():
        x[int(k[1:])] = value
    return x


def data():
    g = log(3.)
    models = {
        "title": dict(beta=beta(x7=g, x11=-g), offsets={}),
        "adjusted": dict(beta=beta(x11=g), offsets={"x": -2*g, "y": g, "z": -g}),
    }
    terms = [["x", 1, 1, 1, 1, 3, 3, 1, 1], ["y", 2, 0, 2, 1, 7, 2, 0, 0],
             ["z", 1, 0, 0, 0, 0, 0, 0, 0], ["w", 3, 2, 1, 0, 4, 1, 0, 0]]
    rows, labels = [], []
    for i in range(72):
        n = 2+i % 3
        topics = [terms[(i+t) % 4] for t in range(n)]
        rows.append(dict(words=5+i % 11, journal="j1" if i < 48 else "j2", topics=topics))
        yes = [(i+3*j) % 7 < 4 for j in range(n)]
        labels.append([[y, y and (i+j) % 3 != 0] for j, y in enumerate(yes)])
    return rows, labels, models


def reference(rows, labels, column):
    # Explicit probabilities and groups. The adjusted parent has no offset
    # for w, an unseen term. y has a stem match but no exact token match.
    quarter_units = {"title": [2, 2, 2, 3], "adjusted": [1, 3, 1, 2]}
    groups = [0, 1, 2, 1]
    out = dict(blocks=[2, 1], statistics={}, quarters={}, parents={})
    for parent, probabilities in quarter_units.items():
        days = []
        for row, flags in zip(rows, labels, strict=True):
            item = [Q(0)]*7
            for topic, pair in zip(row["topics"], flags, strict=True):
                i = "xyzw".index(topic[0])
                p = Q(probabilities[i], 4)
                y = int(pair[column])
                # Recover both polynomial coefficients from the Brier loss
                # at zero and at two full edits of opposite signs.
                base = (y-p)**2
                positive = base-(y-(p+p*(1-p)))**2
                negative = base-(y-(p-p*(1-p)))**2
                item[2*groups[i]] += (positive-negative)/2
                item[2*groups[i]+1] -= (positive+negative)/2
                item[-1] += base
            days.append([x/len(flags) for x in item])
        for key in ("statistics", "quarters", "parents"):
            out[key][parent] = []
        for start in (0, 24, 48):
            def average(i, count):
                section = days[start+i:start+i+count]
                return [round(10**9*sum(col)/count) for col in zip(*section)]

            def moments(values):
                return [values[0:2], values[2:4], values[4:6]]

            later = [average(k, 2) for k in range(12, 24, 2)]
            out["parents"][parent].append([x[-1] for x in later])
            out["statistics"][parent].append(
                [moments(x) for x in [average(0, 6), average(6, 6), *later]])
            out["quarters"][parent].append([moments(average(i, 3)) for i in (0, 3, 6, 9)])
    return out


class CheckPanel(unittest.TestCase):
    def test_exact_periods_and_distinct_flags(self):
        rows, labels, models = data()
        for column in (0, 1):
            panel = reference(rows, labels, column)
            result = check_panel.verify(rows, labels, models, column, panel)
            self.assertEqual(result["journals"], 2)
            self.assertEqual(result["blocks"], 3)
            self.assertEqual(result["probabilities"], 432)
            self.assertEqual(result["rounding"]["values"], 3*2*(8*6+4*6+6))
            self.assertEqual(result["rounding"]["alternate_rounding"], 0)
            json.dumps(result, allow_nan=False)
            with self.assertRaisesRegex(ValueError, "value mismatch"):
                check_panel.verify(rows, labels, models, 1-column, panel)

    def test_adjacent_rounding_only_at_half_boundary(self):
        audit = dict(values=0, exact_half=0, alternate_rounding=0, max_distance_from_half=0.)
        for top, target in ((1, 0), (3, 2), (-1, 0), (-3, -2)):
            check_panel._rounding(top, 2*10**9, target, audit, "tie")
        self.assertEqual(audit["alternate_rounding"], 0)
        check_panel._rounding(-1, 2*10**9, -1, audit, "negative")
        self.assertEqual(audit["alternate_rounding"], 1)
        with self.assertRaises(ValueError):
            check_panel._rounding(1, 3*10**9, 1, audit, "not a tie")
        with self.assertRaises(ValueError):
            check_panel._rounding(1, 2*10**9, 2, audit, "too far")

    def test_reject_misaligned_or_changed_moments(self):
        rows, labels, models = data()
        baseline = reference(rows, labels, 0)
        for key in ("quarters", "parents", "statistics", "blocks"):
            panel = deepcopy(baseline)
            if key == "blocks":
                panel[key].reverse()
            elif key == "parents":
                panel[key]["title"][1][0] += 1
            else:
                panel[key]["adjusted"][0][0][1][1] += 1
            with self.subTest(field=key), self.assertRaises(ValueError):
                check_panel.verify(rows, labels, models, 0, panel)
        for bad in (rows[:-1], rows[24:] + rows[:24], rows[:23]+rows[48:]+rows[23:48]):
            with self.assertRaises(ValueError):
                check_panel.verify(bad, labels[:len(bad)], models, 0, baseline)
        models["adjusted"]["offsets"]["x"] = 0.
        with self.assertRaises(ValueError):
            check_panel.verify(rows, labels, models, 0, baseline)

    def test_descriptor_score_equations_with_nonzero_offsets(self):
        # Identical features and opposing labels. The two fitted offsets are
        # +/- d with d = n / (2*(1+exp(d))) under article weighting.
        n = 32
        pair = [[name, 1, 0, 0, 0, 1, 0, 0, 0] for name in ("x", "y")]
        rows = [dict(words=3, topics=pair)]*n
        labels = [[[True, False], [False, False]]]*n
        lo, hi = 0., float(n)
        for _ in range(80):
            mid = (lo+hi)/2
            if mid < n/(2*(1+exp(mid))):
                lo = mid
            else:
                hi = mid
        d = round(mid, 10)
        models = dict(adjusted=dict(beta=beta(), offsets=dict(x=d, y=-d)),
                      title=dict(beta=beta(), offsets={}))
        result = check_panel.verify_fit(rows, labels, models)
        self.assertLess(result["models"]["adjusted"]["max_tolerance_ratio"], 1)
        for field in ("slope", "offset", "vocabulary"):
            bad = deepcopy(models)
            if field == "slope":
                bad["title"]["beta"][0] = .001
            elif field == "offset":
                bad["adjusted"]["offsets"]["x"] += .001
            else:
                del bad["adjusted"]["offsets"]["x"]
            with self.subTest(field=field), self.assertRaises(ValueError):
                check_panel.verify_fit(rows, labels, bad)

    def test_unpenalized_intercept(self):
        topics = [["x", 1, 1, 1, 1, 1, 1, 1, 1]]
        rows = [dict(words=1, topics=topics)]*4
        labels = [[[i != 0, False]] for i in range(4)]
        b = beta(x0=round(log(3), 10))
        models = dict(title=dict(beta=b, offsets={}), adjusted=dict(beta=b, offsets={"x": 0.}))
        self.assertTrue(check_panel.verify_fit(rows, labels, models)["verified"])


if __name__ == "__main__":
    unittest.main()
