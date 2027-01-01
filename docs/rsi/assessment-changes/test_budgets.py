"""Check the common allowances on fictional submissions, including ties and failures."""
from copy import deepcopy
import csv
import io
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import artificial_table
import budget_paths as path
import budget_report as report
import editions as e
import evidence_tests
import monthly
import public_scores
import recompute_intervals as second
from test_resource_use import sample


def examples():
    rng = Random(837)
    rows = sample()
    for row in rows:
        units = rng.randrange(7)
        row["usage"].update(total_tokens=units+2, input_tokens=2, cached_input_tokens=0,
                            output_tokens=units, reasoning_output_tokens=units//2)
    return rows


def source():
    sizes, raw = artificial_table.archive()[-2:]
    data = monthly.parse(raw)
    total = monthly.total(data[str(i)] for i in range(22))
    table = public_scores.stable(evidence_tests.performance(total))
    return data, sizes, table


def parse(value):
    return list(csv.DictReader(io.StringIO(value.decode("ascii"))))


class Clocks(TestCase):
    def test_same_tick(self):
        self.assertEqual(path.weights((0, 0, 2, 2, 3), 3), (0, 2, 0, 1, 1))
        self.assertEqual(path.weights((0, 0, 0, 0, 0), 0), (0, 0, 0, 0, 1))
        self.assertRaises(ValueError, path.weights, (0, 2, 2, 3, 5), 4)
        self.assertRaises(ValueError, path.weights, (0, 2, 0, 3, 5), 6)

    def test_slots(self):
        rows = examples()
        for row in rows:
            if row["case"].endswith("-shared-1") or "-swapped-" in row["case"]:
                row["usage"]["total_tokens"] = 10**15
        ledger, missing = path.costs(rows, "total_tokens")
        self.assertEqual((len(ledger), missing), (36, 0))
        self.assertLessEqual(max(x[-1] for x in ledger.values()), 32)
        invalid = next(r for r in rows if r["rule"] is None and "-paired-" in r["case"])
        invalid["usage"]["total_tokens"] += 500
        changed, _ = path.costs(rows, "total_tokens")
        self.assertEqual(sum(changed[k][-1] - ledger[k][-1] for k in ledger), 500)
        invalid["usage"]["total_tokens"] = None
        self.assertEqual(path.costs(rows, "total_tokens"), (None, 1))

    def test_reject_bad_counts_and_duplicates(self):
        rows = examples()
        self.assertRaises(ValueError, path.costs, rows[1:]+rows[1:2], "output_tokens")
        self.assertRaises(ValueError, path.costs, rows[:-1], "output_tokens")
        self.assertRaises(ValueError, path.costs, rows, "cached_input_tokens")
        trial = next(r for r in rows if "-displaced-" in r["case"])
        for value in (-2, False, 1.0):
            trial["usage"]["output_tokens"] = value
            self.assertRaises(ValueError, path.costs, rows, "output_tokens")


class Results(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.args = source()

    def test_literal_budgets(self):
        receipts = examples()
        (curve, gains), info = report.summary(receipts, *self.args, draws=120)
        costs = {r["case"]: r["usage"] for r in receipts}
        total = monthly.total(self.args[0][str(i)] for i in range(22))
        curve, gains = parse(curve), parse(gains)
        def score(arm, b, g):
            return total[second.history(b, arm, g)]
        for unit, record in info.items():
            cap = record["horizon"]
            means = {k: [] for k in path.INDEX}
            for t in range(cap+1):
                totals = {"initial": [score("paired", b, 1) for b in range(12)]}
                for arm in path.ARMS:
                    stage = []
                    for b in range(12):
                        left = t
                        for g in range(2, 6):
                            left -= costs[second.history(b, arm, g)][unit]
                            if left < 0:
                                stage.append(g-1)
                                break
                        else:
                            stage.append(5)
                    row, = [s for s in curve if s["arm"] == arm and s["counter"] == unit
                            and int(s["from_tokens"]) <= t <= int(s["through_tokens"])]
                    self.assertEqual([int(row[f"G{g}"]) for g in range(1, 6)],
                                     [stage.count(g) for g in range(1, 6)])
                    totals[arm] = [score(arm, b, g) for b, g in enumerate(stage)]
                for (arm, key), seq in means.items():
                    value = sum(r[key] - p[key] for r, p in zip(totals[arm], totals["paired"], strict=True))
                    seq.append(-value if key == "A" else value)
            for (ref, field), seq in means.items():
                row, = [s for s in gains if (s["counter"], s["reference"], s["score"]) == (unit, ref, field)]
                self.assertAlmostEqual(float(row["improvement"]), sum(seq)/(len(seq)*12*230*10**6), places=11)
                self.assertEqual(int(row["positive_budgets"]), sum(v > 0 for v in seq))
                self.assertEqual(int(row["negative_budgets"]), sum(v < 0 for v in seq))
                self.assertEqual(int(row["tied_budgets"]), seq.count(0))

    def test_missing_output_and_zero(self):
        rows = examples()
        for row in rows:
            row["usage"]["output_tokens"] = 0
        (_, results), record = report.summary(rows, *self.args, draws=32)
        self.assertEqual(record["output_tokens"]["horizon"], 0)
        self.assertEqual(len(parse(results)), 30)
        next(r for r in rows if "-withheld-" in r["case"])["usage"]["output_tokens"] = None
        (curve, results), record = report.summary(rows, *self.args, draws=32)
        self.assertEqual(record["output_tokens"], {"missing": 1})
        self.assertEqual(len(parse(results)), 15)
        self.assertTrue(all(s["counter"] == "total_tokens" for s in parse(curve)))

    def test_disagreeing_evidence(self):
        rows = examples()
        data, sizes, table = deepcopy(self.args)
        table["paired.G5"]["scores"]["D"] += .01
        self.assertRaises(ValueError, report.summary, rows, data, sizes, table, draws=23)
        with patch.object(second, "direct", return_value=123.0):
            self.assertRaises(ValueError, report.summary, rows, *self.args, draws=23)
        for r in rows:
            r["usage"]["total_tokens"] = 10**16
        with self.assertRaisesRegex(ValueError, "overflow"):
            report.summary(rows, *self.args, draws=23)

    def test_release_and_replay(self):
        data, sizes, table = self.args
        meta = dict(primary=230, first_months=sizes,
                    retained=data["reduced"]["fixed"]["n"])
        meta["excluded"] = 230 - meta["retained"]
        with TemporaryDirectory() as folder:
            tmp = Path(folder).resolve()
            for file in report.CODE:
                e.put(tmp/file, e.read(report.HERE/file))
            hashes = {"cells.csv": e.put(tmp/"cells.csv", monthly.export(data)),
                      "trajectories.json": e.put(tmp/"trajectories.json", e.pack(table))}
            stats = e.put(tmp/"statistics.lock", e.pack(dict(files=hashes)))
            usage = e.put(tmp/"usage.json", e.pack(dict(final="a"*64)))
            with (patch.object(e, "ROOT", tmp), patch.object(report, "HERE", tmp),
                  patch.object(report.ci, "DRAWS", 42),
                  patch.object(report.gate, "accepted", return_value=examples()),
                  patch.object(report.readback, "receipts", return_value=(meta, None, None)),
                  patch.object(e, "private", side_effect=AssertionError("no archive"))):
                check = report.release(stats, usage, True)
                self.assertEqual(report.release(stats, usage, False), check)
                self.assertRaises(ValueError, report.release, stats, usage, True)
                self.assertRaises(ValueError, report.release, stats, "0"*64, False)
                self.assertRaises(ValueError, report.release, "0"*64, usage, False)
                bound = e.document(tmp/"budget.lock", check)
                self.assertEqual(bound["draws"], 42)
                for file, key in bound["files"].items():
                    target = tmp/file
                    original = e.read(target, key)
                    target.write_bytes(original+b"\n")
                    self.assertRaises(ValueError, report.release, stats, usage, False)
                    target.write_bytes(original)
                (tmp/"budget.lock").write_bytes(b"{}\n")
                self.assertRaises(ValueError, report.release, stats, usage, False)
