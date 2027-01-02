"""Exercise short histories, integration, masking and statistical reconciliation."""
import csv
import io
from copy import deepcopy
from dataclasses import replace
from random import Random
from unittest import TestCase
from unittest.mock import patch

import prefix_forecasts as short
import prefix_totals as scores
import budget_curves as curves

from source import SUBJECTS
import alert_aggregate as agg
import alert_inputs
import alert_paths
import alert_summary
from test_alert_paths import example, invented


def records(raw):
    return list(csv.DictReader(io.StringIO(raw.decode("ascii"))))


class Shorter(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.authors = invented()
        cls.pairs = short.interpreters(cls.authors)
        cases = alert_inputs.subjects(*example())
        versions = alert_paths.histories(cls.authors)[0]
        cls.items = [replace(cases[n+i], number=i, period=t) for n in (0, 300) for i, t in enumerate((0, 29))]
        cls.projected = [alert_paths.project(item, versions) for item in cls.items]
        cls.key = "alert36-03-matched-5"
        cls.pair = cls.pairs[agg.CASES.index(cls.key)]
        cls.ep = cls.items[0].episode
        cls.prior = cls.projected[0]["programs"][cls.key]

    def test_product_weights_and_single_rounding(self):
        self.assertEqual(short.integrate([432], []), 432)
        self.assertEqual(short.integrate([100, 101], [500]), 101)
        self.assertEqual(short.integrate([100, 101, 100, 100], [500, 500]), 100)
        self.assertEqual(short.integrate([100, 100, 900, 100], [200, 800]), 132)
        rng = Random(17003)
        for _ in range(20):
            v = [rng.randint(10, 990) for _ in range(16)]
            rates = [rng.randint(10, 990) for _ in range(4)]
            self.assertEqual(short.integrate(v, rates), alert_paths.response.weighted(v, rates)[0])
        for p, r in (([25, 15], []), ([29], [1000]), ([0], []), ([False], [])):
            self.assertRaises(ValueError, short.integrate, p, r)

    def test_prefix_cannot_see_later_features_or_flags(self):
        cases, flags = tuple(self.ep.cases), tuple(self.ep.known)
        original = short.paths.second.oracle.predict
        for k in (1, 2, 3):
            with patch.object(short.paths.second.oracle, "predict", wraps=original) as predict:
                (d, blind), patterns = short.shorter(self.pair, cases[:k], flags[:k], cases[4])
            self.assertEqual(d, patterns[short.PATTERNS[k].index(flags[:k])])
            self.assertTrue(10 <= blind <= 990)
            self.assertEqual(predict.call_count, 2**k)
            for call in predict.call_args_list:
                rows, bits, _ = call.args
                self.assertEqual(rows[k:], [rows[k]]*(5-k))
                self.assertEqual(bits[k:], (0,)*(4-k))
            self.assertRaises(ValueError, short.shorter, self.pair, cases[:k+1], flags[:k], cases[4])

    def test_single_disagreement_at_any_prefix_stops_replay(self):
        cases, flags = tuple(self.ep.cases), tuple(self.ep.known)
        actual = short.paths.second.oracle.predict

        def corrupt(rows, bits, other):
            a, b, c, d = actual(rows, bits, other)
            if bits == (1, 0, 0, 0):
                b[2] += 1
            return a, b, c, d

        with patch.object(short.paths.second.oracle, "predict", side_effect=corrupt):
            self.assertRaises(ValueError, short.series, self.pair, cases, flags, self.prior)
        for key in ("C", "D", "K", "patterns"):
            altered = deepcopy(self.prior)
            if key == "patterns":
                altered["patterns"][5] += 1
            else:
                altered["forecasts"][key] += 1
            self.assertRaises(ValueError, short.series, self.pair, cases, flags, altered)

    def test_integer_totals_and_reconciliation(self):
        rows = [short.one((self.pairs, tuple(i.episode.cases), tuple(i.episode.known), row["programs"]))[0]
                for i, row in zip(self.items, self.projected, strict=True)]
        flags = (0, 1, 1, 0)
        index = [(i.field, i.number, i.period) for i in self.items]
        main = agg.accumulate([(r, b"") for r in self.projected], flags, index)
        earlier = scores.by_month(rows, flags, self.items)
        self.assertRaises(ValueError, scores.by_month, rows, flags[:-1], self.items)
        self.assertRaises(ValueError, scores.by_month, rows, (True, 1, 1, 0), self.items)
        for f in SUBJECTS:
            raw = scores.render(f, earlier[f], main[f])
            self.assertEqual(1+30*153, len(raw.splitlines()))
            self.assertEqual(scores.parse(f, raw, main[f]), earlier[f])
            self.assertRaises(ValueError, scores.parse, f, raw.replace(b"2022-07", b"2022-08", 1), main[f])
            self.assertRaises(ValueError, scores.parse, f, raw+raw.splitlines(keepends=True)[1], main[f])
            changed = deepcopy(earlier[f])
            changed[0][self.key]["n"] += 1
            self.assertRaises(ValueError, scores.render, f, changed, main[f])
            changed[0][self.key]["n"] -= 1
            changed[1][self.key]["K2"] = 1
            self.assertRaises(ValueError, scores.render, f, changed, main[f])
        baseline = alert_summary.report(main, draws=53)["comparisons.csv"]
        outputs, checks = curves.report(main, earlier, baseline, count=53)
        self.assertEqual(checks["primary_pairs"], 30)
        self.assertGreater(checks["omitted"], 0)
        levels, changes = [records(outputs[name]) for name in curves.FILES]
        self.assertEqual(len(levels), 204)
        self.assertEqual(len(changes), 150)
        self.assertTrue(all(r["A"] == r["T"] == "0.000000000000" and r["D"] == r["K"]
                            for r in levels if r["observations"] == "0"))
        for r in changes:
            f, k, m, ref = (r[x] for x in ("field", "observations", "metric", "reference"))
            options = {(i["history"], int(i["generation"])): float(i[m]) for i in levels
                       if i["field"] == f and i["observations"] == k}
            baseline_key, = [(a, g) for n, a, g in curves.REFERENCES if n == ref]
            delta = options["matched", 5]-options[baseline_key]
            self.assertAlmostEqual(float(r["point"]), -delta if m == "D" else delta, places=10)
        prior = records(baseline)
        next(r for r in prior if r["contrast"] == "D_G5_ordinary")["high"] = "1.000000000000"
        self.assertRaises(ValueError, curves.report, main, earlier, alert_summary.as_csv(prior), 53)
