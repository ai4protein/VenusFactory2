"""Tests of the observation comparison, using only artificial forecasts and labels."""
from copy import deepcopy
import csv
from fractions import Fraction
import io
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import artificial_table
import conditional_gain as gain
import editions as e
import fictional
import monthly
import observation_response as r


def parse(raw):
    return list(csv.DictReader(io.StringIO(raw.decode("ascii"))))


def predictions(case):
    row = []
    for key in r.CASES:
        v = case["programs"][key]["forecasts"]
        row.append([v["C"], v["D"], (v["C"]+v["D"])//2, v["C"]])
    return row


def counts():
    result = {}
    for key in r.GROUPS:
        result[key] = dict.fromkeys(r.COLUMNS, 2760)
    return result


class Weights(TestCase):
    def test_enumeration(self):
        rng = Random(3753)
        for _ in range(30):
            prior = [rng.randrange(10, 991) for _ in range(4)]
            forecasts = [rng.randrange(10, 991) for _ in range(16)]
            self.assertEqual(r.weighted(forecasts, prior), r.reduce_pairs(forecasts, prior))
            exact = Fraction()
            for code, value in enumerate(forecasts):
                mass = Fraction(1)
                for i, prob in enumerate(prior):
                    mass *= Fraction(prob if code & (8 >> i) else 1000-prob, 1000)
                exact += mass*value
            weighted, uniform = r.weighted(forecasts, prior)
            self.assertEqual(weighted, int(exact+Fraction(1, 2)))
            self.assertEqual(uniform, (sum(forecasts)+8)//16)
        self.assertEqual(r.weighted([500, 501]*8, [500]*4), (501, 501))
        self.assertRaises(ValueError, r.weighted, [500]*16, [100, 100, 100, 0])

    def test_bits(self):
        self.assertEqual(r.responsive([410]*16), [0]*4)
        for i in range(4):
            values = [100+700*z[i] for z in r.PATTERNS]
            self.assertEqual(r.responsive(values), [int(i == j) for j in range(4)])
            pos = [100, 300, 500, 900]
            self.assertEqual(r.weighted(values, pos), (100+7*pos[i]//10, 450))
        self.assertEqual(r.responsive([410]*15+[411]), [1]*4)


class Replays(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.episodes = fictional.new_cases()[-1][:2]
        cls.rules = fictional.rules()
        cls.tables = artificial_table.archive()[0][:2]

    def records(self):
        return ((entry, e.pack(entry)) for entry in self.tables)

    def test_all_histories(self):
        a, b = [r.project(r.forecasters(self.rules, flag), self.episodes, self.records(), flag)
                for flag in (False, True)]
        self.assertEqual(a, b)
        self.assertEqual(len(a[0]), len(self.episodes))
        self.assertTrue(any(g["variable"] for g in a[1].values()))
        self.assertEqual(len(a[0][0]), 180)
        self.assertIn(None, [v["rule"] for v in self.rules])
        self.assertEqual(a[3], e.sha(b"".join(raw for _, raw in self.records())))

    def test_missing_rule_and_change(self):
        first = self.episodes[0]
        for value in (350, 351):
            values, summary = r.check(first, {"C": 300, "D": value}, 300, [value]*16, (value, value))
            self.assertEqual(values, [300, value, value, value])
            self.assertEqual(summary, (1, 0, 0, 0, 0, 0, 0, 0, 0))
        for label in ("C", "D"):
            base = dict(C=300, D=350)
            base[label] += 1
            self.assertRaises(ValueError, r.check, first, base, 300, [350]*16, (350, 350))
        replacement = [dict(case=key, rule=None, status="invalid_expression") for key in r.CASES]
        self.assertRaises(ValueError, r.forecasters, replacement, False)
        replacement = [dict(row, rule=None, status="invalid_expression") for row in self.rules]
        main = r.forecasters(replacement, False)
        other = r.forecasters(replacement, True)
        key = monthly.item(0, "paired", 5)
        self.assertEqual(r.using_scientist(first, main[key]), r.using_oracle(first, other[key]))

    def test_order_and_scope(self):
        with (patch.object(r.gate, "ensure_closed", side_effect=ValueError("past cutoff")),
              patch.object(r.gate, "released", side_effect=AssertionError("input read"))):
            with self.assertRaisesRegex(ValueError, "past cutoff"):
                r.calculate("a"*64, True)
        malformed = counts()
        g = next(iter(malformed))
        malformed[g]["bit1"] += 1
        self.assertRaises(ValueError, r.validate, malformed, 230)
        self.assertRaises(ValueError, r.validate, counts(), 229)


class Decomposition(TestCase):
    @classmethod
    def setUpClass(cls):
        records, cls.labels, cls.months, _, cls.sizes, cls.primary = artificial_table.archive()
        cls.table = monthly.parse(cls.primary)
        samples = [predictions(obj) for obj in records]
        cls.scores = [samples[t % 4] for t in range(230)]
        cls.raw = gain.cells(cls.scores, cls.labels, cls.months)
        cls.data = gain.parse(cls.raw, cls.table)

    def test_recovery(self):
        rows = parse(gain.means(self.data, counts()))
        self.assertEqual(len(rows), 30)
        for row in rows:
            c, d, a, b, first, second = (float(row[k]) for k in gain.MEANS[2:8])
            for left, right in ((c-d, a), (c-b, first), (b-d, second), (first+second, a)):
                self.assertAlmostEqual(left, right, places=11)
            if row["weights"] == "uniform":
                self.assertEqual(first, 0.0)
                self.assertEqual(second, a)

    def test_gain_intervals(self):
        output = parse(gain.gains(self.data, self.sizes, 254))
        self.assertEqual(len(output), 20)
        check = [row for row in output if row["component"] == "without_outcomes"
                 and row["weights"] == "uniform"]
        self.assertEqual(len(check), 5)
        for row in check:
            self.assertTrue(all(float(row[k]) == 0 for k in gain.GAINS[3:]))
        names = [("G5-G1", 1), ("G5-G3", 3)]
        for name, baseline in names:
            estimate = sum(float(x["estimate"]) for x in output
                           if x["weights"] == "position" and x["contrast"] == name)
            value = sum(self.table[str(m)][monthly.item(b, "paired", g)]["A"] * sign
                        for m in range(22) for b in range(12) for g, sign in ((5, 1), (baseline, -1)))
            self.assertAlmostEqual(estimate, value/(2760*10**6), places=11)
        with patch.object(gain.other, "direct", return_value=42):
            self.assertRaises(ValueError, gain.gains, self.data, self.sizes, 25)

    def test_changed_sources(self):
        broken = deepcopy(self.data)
        broken[0][r.CASES[0]][1] += 1
        self.assertRaises(ValueError, gain.parse, gain.export(broken), self.table)
        self.assertRaises(ValueError, gain.parse, self.raw[:-1], self.table)
        self.assertRaises(ValueError, gain.cells, self.scores[1:], self.labels, self.months)
        self.assertRaises(ValueError, gain.cells, self.scores, [True]*230, self.months)
        self.assertRaises(ValueError, gain.gains, self.data, self.sizes[:-1], 10)
        self.assertEqual(gain.export(self.data), self.raw)

    def test_public_reproduction(self):
        sample = dict(primary=230, first_months=self.sizes, retained=self.table["reduced"]["fixed"]["n"])
        sample["excluded"] = 230-sample["retained"]
        with TemporaryDirectory() as folder:
            tmp = Path(folder).resolve()
            scripts = r.methods()
            sealed = dict(projection={"sha256": "2"*64}, observations=None)
            earlier = dict(scripts=scripts, predictions="2"*64, replay="a"*64, counts=counts(),
                           cases=180, manuscripts=230, vectors=662400)
            inputs = e.put(tmp/"response.lock", e.pack(earlier))
            hashed = e.put(tmp/"cells.csv", self.primary)
            out = e.put(tmp/"outcomes.lock", e.pack(dict(replay=earlier["replay"])))
            stats = e.put(tmp/"statistics.lock", e.pack(dict(files={"cells.csv": hashed}, outcomes=out)))
            sealed["observations"] = e.put(tmp/"observations.lock", e.pack(dict(sample=sample)))
            with (patch.object(gain, "HERE", tmp), patch.object(gain, "PROOF", tmp/"conditional.lock"),
                  patch.object(r, "PROOF", tmp/"response.lock"),
                  patch.object(gain.gate, "REVEALED", tmp/"outcomes.lock"),
                  patch.object(gain.gate, "INPUT", tmp/"observations.lock"),
                  patch.object(gain.gate, "certified", return_value=sealed),
                  patch.object(gain.ci, "DRAWS", 30),
                  patch.object(e, "private", side_effect=AssertionError("no private archive"))):
                with patch.object(gain, "table_from_archive", return_value=self.raw):
                    signature = gain.publish(stats, inputs, "--record")
                    self.assertEqual(gain.publish(stats, inputs, "--check"), signature)
                    self.assertRaises(ValueError, gain.publish, stats, inputs, "--record")
                self.assertEqual(gain.publish(stats, inputs, "--public"), signature)
                for filename in [*gain.FILES, "conditional.lock", "observations.lock", "response.lock"]:
                    f = tmp/filename
                    value = e.read(f)
                    f.write_bytes(value+b" ")
                    self.assertRaises(ValueError, gain.publish, stats, inputs, "--public")
                    f.write_bytes(value)
