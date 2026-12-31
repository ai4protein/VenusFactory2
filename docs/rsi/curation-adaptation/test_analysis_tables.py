"""End-to-end readback of synthetic grouped outcomes, with both client cohorts."""
import copy
import csv
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import numpy as np

import analysis_tables as t
import assess_panels as a
from index_inputs import pack
from test_sealed_routes import random_trial


def inflated(source, n):
    """Repeat one artificial path n times, including any empty cells."""
    data = json.loads(pack(source))
    for rows in data.values():
        for record in rows:
            if type(record[-1]) is int:
                record[-1] *= n
            else:
                for field in record[-1]:
                    record[-1][field] *= n
    return data


def read(bundle, base):
    return list(csv.DictReader(bundle[base + ".csv"].decode().splitlines()))


def material():
    session, pair, block = random_trial()
    active = session.evaluate(block, pair.support, pair.target.document)
    empty = a.f.Block(((a.f.h.w.p.INITIAL, None, None, None, None, None),) * 3)
    idle = session.evaluate(empty, pair.support, pair.target.document)
    labels = pair.target.mask
    totals = a.Counts()
    for p in (idle, active):
        totals.before(p)
        totals.after(p, labels)
    outcomes = [a.summarized(p.book, labels) for p in (idle, active)]
    upper = {}
    agreement, details, summaries, panel_curves, crosses = {}, {}, {}, {}, {}
    for key, (n, m, _) in a.infer.PANELS.items():
        drop = 15 if key == "same" else 5
        frame = a.infer.Frame(key, tuple(j % m for j in range(n)), tuple(j < drop for j in range(n)))
        values = np.array([[outcomes[j // 6][0]] * n for j in range(12)], dtype=np.int64)
        bounds = np.array([[(idle, active)[j // 6].limits] * n for j in range(12)], dtype=np.int64)
        paths = [[outcomes[j // 6][1]] * n for j in range(12)]
        record, _, panel_curves[key], crosses[key] = a.counted(frame, values, paths)
        summaries[key] = dict(record, target_hits=[[labels.bit_count(), n]], empty_targets=0 if labels else n)
        upper[key] = a.ceilings(frame, bounds)
        agreement[key] = inflated(totals.export(True), n * 6)
        details[key] = inflated(totals.export(False), n * 6)
    submissions = a.repetition([empty] * 6 + [block] * 6)
    joint = dict(assessments=summaries, judgments=a.infer.judge(list(summaries.values())),
                 empty_targets=0 if labels else 226, draws=50000, percentiles=[39, 1250, 48749], unit=384)
    series = dict(columns=["metric", "arm", "generation", "precision_or_difference", "sensitivity"],
                  panels=panel_curves)
    return (upper, agreement, submissions), (upper, joint, series, details, crosses)


class Readback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pre, cls.post = material()

    def test_shapes(self):
        a1 = t.early(*self.pre)
        a2 = t.late(*self.post)
        self.assertEqual(len(a1), 4)
        self.assertEqual(len(a2), 5)
        self.assertEqual(sum(len(x.splitlines()) - 1 for x in a1.values()), 420)
        self.assertEqual(sum(len(x.splitlines()) - 1 for x in a2.values()), 1000)
        self.assertEqual(sum(int(x["available"]) for x in read(a1, "offer_counts")), 72)
        self.assertTrue(all(x["same_transfer"] == "" for x in read(a1, "early_agreement") if x["mode"] == "Z"))
        contrasts = read(a2, "contrasts")
        self.assertTrue(any(float(x["blocks_00_05"]) != float(x["blocks_06_11"]) for x in contrasts))
        for x in contrasts:
            self.assertAlmostEqual(float(x["estimate"]) * 2, float(x["blocks_00_05"]) + float(x["blocks_06_11"]))
        for row in read(a2, "transition_summary"):
            self.assertEqual(int(row["errors_after"]) - int(row["errors_before"]),
                             int(row["introduced"]) - int(row["corrected"]))
        for row in read(a2, "choices"):
            self.assertEqual(int(row["n"]), sum(int(row[k]) for k in ("keep", "install", "return")))
        for row in read(a2, "generation_means"):
            self.assertAlmostEqual(float(row["G5_minus_G2"]), float(row["G5"]) - float(row["G2"]))

    def test_rejection(self):
        with self.assertRaises(ValueError):
            t.csv_bytes("a b", [(0, 1, 2)])
        with self.assertRaises(ValueError):
            t.csv_bytes("a b", [(0, float("nan"))])
        with self.assertRaises(ValueError):
            t.run(["--record", "x"])
        with self.assertRaises(ValueError):
            t.run(["--replace", "a" * 64])
        altered = copy.deepcopy(self.pre)
        altered[2]["rows"].pop()
        with self.assertRaises(ValueError):
            t.early(*altered)
        altered = copy.deepcopy(self.post)
        altered[1]["assessments"]["other"]["rows"][6]["estimate"] += 0.001
        with self.assertRaises(ValueError):
            t.late(*altered)
        changed = copy.deepcopy(self.post)
        changed[-1]["same"]["primary"][0][0][5] += 1
        with self.assertRaises(ValueError):
            t.late(*changed)
        changed = copy.deepcopy(self.post)
        changed[1]["judgments"]["all"] = not changed[1]["judgments"]["all"]
        with self.assertRaises(ValueError):
            t.late(*changed)

    def test_exclusive(self):
        with tempfile.TemporaryDirectory() as d, patch.object(t, "ROOT", Path(d).resolve()), patch("builtins.print"):
            first = t.early(*self.pre)
            t.deliver(first, True)
            t.deliver(first, False)
            with self.assertRaises(ValueError):
                t.deliver(first, True)
            with self.assertRaises(ValueError):
                t.deliver({"../fail.csv": b"error"}, True)
            with self.assertRaises(ValueError):
                t.deliver({"early_bounds.csv": b"changed"}, False)
            (t.ROOT / "target.lock").touch()
            with self.assertRaises(ValueError):
                t.run(["--record-scope", "0" * 64])


if __name__ == "__main__":
    unittest.main()
