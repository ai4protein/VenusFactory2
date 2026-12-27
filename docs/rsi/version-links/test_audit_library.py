"""Self-contained anonymous fixtures. No fitting code or private inputs."""

from copy import deepcopy
from hashlib import sha256
import json
from math import exp, nextafter
from types import SimpleNamespace
import unittest

import audit_library as audit


def wire(x):
    return (json.dumps(x, sort_keys=True, separators=(",", ":")) + "\n").encode()


def digest(x):
    return sha256(wire(x)).hexdigest()


def example(i, year, y, s=.5, literal=True):
    return dict(q=f"{year}-{i:03d}", year=year, journal="one", literal=literal,
                nonempty=True, available=True, correct=y, features=[float(literal), 0., s] + [0.]*7)


def fixture(n=100):
    """Balanced identical training features imply a zero logistic optimum.

    Every recommendation is present. All review distances tie for each method.
    The sole 2021 correct recommendation is last, outside the review budget.
    """
    rows = []
    state = SimpleNamespace(rate=.5, knots=(.5,), levels=(.5,), coefficients=(0.,)*11,
                            gradient_inf=0.)
    prediction = dict(rate=.5, exact=0., literal=1., cosine=.5, isotonic=.5, ridge=.5)
    projection = sha256()
    years = {}
    for year, count in ((2019, 2), (2020, 2), (2021, n)):
        cohort = [example(i, year, i == count-1) for i in range(count)]
        names = [r["q"] for r in cohort]
        rows.extend(cohort)
        projection.update(wire(dict.fromkeys(names, prediction)))
        methods = {}
        budget = count//10
        for method, p in prediction.items():
            fp = count-1 if p == 1 else 0
            fn = int(p != 1)
            covered = budget if fp else 0
            room = min(budget, fp+fn) - covered
            methods[method] = dict(brier=(fp+fn)/count if p != .5 else .25,
                                   errors=fp+fn, false_match=fp, missed=fn,
                                   budget=budget, reviewed=budget, covered=covered,
                                   maximum=covered+room, room=room, possible=room*100 >= count,
                                   cutoff_tie=budget > 0, queue=digest(names[:budget]))
        block = dict(size=count, journals=1, largest=count, absent=0, present=count,
                     present_correct=1, present_wrong=count-1, present_empty=0,
                     absent_proposed=0, absent_empty=0, proposals=count, methods=methods)
        years[str(year)] = dict(all=block, literal=deepcopy(block), earlier_journals=int(year>2019))
    return rows, dict(years=years, predictions=projection.hexdigest(), selected="rate",
                      source=digest(rows), review_possible=n <= 100), state


class AuditTest(unittest.TestCase):
    def test_full_denominator_ties_and_exact_stop(self):
        for n in (100, 101):
            report = audit.verify(*fixture(n))
            self.assertEqual(report["queries"], n+4)
            self.assertEqual(report["denominator"], n)
            self.assertEqual(report["room"], 1)
            self.assertEqual(report["review_possible"], n == 100)

    def test_wrong_selection_queue_and_stop_detected(self):
        for field, bad in (("selected", "cosine"), ("selected", "exact"),
                           ("review_possible", False), ("predictions", "0"*64), ("source", "")):
            rows, report, state = fixture()
            report[field] = bad
            with self.subTest(field=field), self.assertRaises(ValueError):
                audit.verify(rows, report, state)
        for field, bad in (("budget", 9), ("covered", 1), ("brier", .2500001),
                           ("cutoff_tie", False), ("queue", "0"*64), ("room", 9),
                           ("possible", 1)):
            rows, report, state = fixture()
            report["years"]["2021"]["literal"]["methods"]["ridge"][field] = bad
            with self.subTest(field=field), self.assertRaises(ValueError):
                audit.verify(rows, report, state)
        rows, report, state = fixture()
        report["years"]["2020"]["all"]["present_correct"] = 2
        with self.assertRaises(ValueError):
            audit.verify(rows, report, state)

    def test_rounded_brier_never_breaks_the_selection_tie(self):
        rows, report, state = fixture()
        report["years"]["2020"]["all"]["methods"]["rate"]["brier"] = nextafter(.25, 1.)
        self.assertEqual(audit.verify(rows, report, state)["selected"], "rate")

    def test_gradient_and_pava_checks(self):
        for field, bad in (("rate", .4), ("knots", (.4,)), ("levels", (.4,)),
                           ("coefficients", (.01,)+(0.,)*10), ("gradient_inf", 1e-6)):
            rows, report, state = fixture()
            setattr(state, field, bad)
            with self.subTest(field=field), self.assertRaises(ValueError):
                audit.verify(rows, report, state)
        tied = [(.1, False), (.2, True), (.2, False), (.2, True), (.4, False), (.6, True)]
        rows = [example(i, 2019, hit, x) for i, (x, hit) in enumerate(tied)]
        knots, levels = audit._calibration(rows[::-1])
        self.assertEqual(knots, (.1, .2, .4, .6))
        self.assertEqual(levels, (0., .5, .5, 1.))
        for x, y in ((0., 0.), (.2, .5), (.3, .5), (.5, .75), (.8, 1.)):
            self.assertAlmostEqual(audit._interpolate(knots, levels, x), y)

    def test_nonzero_ridge_with_penalized_intercept(self):
        # The intercept and literal coefficient are identical on constant rows.
        # Find their common value by bisection of b = 7 / (1+exp(2*b)).
        lo, hi = 0., 7.
        for _ in range(70):
            mid = (lo+hi)/2
            if mid < 7/(1+exp(2*mid)):
                lo = mid
            else:
                hi = mid
        rows = [example(i, 2019, True, 0.) for i in range(7)]
        state = SimpleNamespace(rate=1., knots=(0.,), levels=(1.,), gradient_inf=0.,
                                coefficients=(mid, mid)+(0.,)*9)
        rate, knots, levels, beta, norm = audit._fit_check(rows, state)
        self.assertLess(norm, 1e-12)
        estimates = audit._probabilities(rows[0]["features"], rate, knots, levels, beta)
        self.assertAlmostEqual(estimates["ridge"], 1-mid/7)

    def test_abstentions_consume_no_budget_and_all_flow_cells(self):
        rows = [example(i, 2021, i == 8) for i in range(40)]
        for i, r in enumerate(rows):
            r["available"] = i in (0, 8, 9)
            if i not in (7, 8, 9):
                r.update(nonempty=False, features=None)
        pred = {r["q"]: dict.fromkeys(audit.METHODS, .6 if r["nonempty"] else 0.) for r in rows}
        block = audit._population(rows, pred)
        self.assertEqual([block[k] for k in ("present_correct", "present_wrong", "present_empty",
                                            "absent_proposed", "absent_empty")], [1, 1, 1, 1, 36])
        for result in block["methods"].values():
            self.assertEqual((result["budget"], result["reviewed"], result["covered"]), (4, 3, 2))
            self.assertFalse(result["cutoff_tie"])
        self.assertIsNone(audit._population([], {}))

    def test_distinct_scores_are_not_rounded_into_a_tie(self):
        rows = [example(i, 2020, False) for i in range(10)]
        pred = {r["q"]: {"ridge": .9} for r in rows}
        pred[rows[0]["q"]]["ridge"] = nextafter(.5, 1.)
        pred[rows[1]["q"]]["ridge"] = .5
        result = audit._review(rows, pred, "ridge")
        self.assertEqual(result["false_match"], 9)
        self.assertEqual(result["queue"], digest([rows[1]["q"]]))
        self.assertFalse(result["cutoff_tie"])
        self.assertEqual(result["covered"], 0)

    def test_invalid_flow_and_empty_splits(self):
        rows, report, state = fixture()
        for invalid in (rows[2:], rows + [rows[0]], rows[:4]):
            with self.assertRaises(ValueError):
                audit.verify(invalid, report, state)
        for update in (dict(available=False), dict(nonempty=False), dict(literal=False),
                       dict(features=[float("nan")]*10), dict(year=2018)):
            bad = deepcopy(rows)
            bad[1].update(update)
            with self.assertRaises(ValueError):
                audit.verify(bad, report, state)
        for r in rows[:2]:
            r.update(nonempty=False, correct=False, features=None)
        with self.assertRaises(ValueError):
            audit.verify(rows, report, state)


if __name__ == "__main__":
    unittest.main()
