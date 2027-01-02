"""Check the data available to readers without exposing any source records."""
import csv
import io
import json
from unittest import TestCase

from source import SUBJECTS
from test_alert_aggregate import fake_months
import alert_summary as summary


class Reporting(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.synthetic = fake_months()
        cls.output = summary.report(cls.synthetic, draws=113)

    def read(self, name):
        return list(csv.DictReader(io.StringIO(self.output[name+".csv"].decode())))

    def test_tables(self):
        self.assertEqual(tuple(self.output), summary.OUTPUT)
        self.assertEqual(len(self.read("trajectories")), 34)
        self.assertEqual(len(self.read("baselines")), 28)
        self.assertEqual(len(self.read("errors")), 340)
        self.assertEqual(len(self.read("transitions")), 36)
        self.assertEqual(len(self.read("comparisons")), 204)
        self.assertEqual(summary.rate(0, 0), "")
        self.assertEqual(summary.rate(0, 1), "0.000000000000")

    def test_joint_requires_every_field_and_contrast(self):
        record = json.loads(self.output["evidence.json"])
        self.assertEqual(record["resampling"]["draws"], 113)
        self.assertGreater(record["resampling"]["omitted"], 0)
        self.assertFalse(record["joint"]["RQ3"] or record["joint"]["RQ4"])
        self.assertEqual(record["checked_endpoints"], 468)
        for field in SUBJECTS:
            rows = record["subjects"][field]
            self.assertEqual(rows["error_harm_return"]["required"], 5)
            self.assertEqual(rows["RQ3"]["required"], 33)
            self.assertEqual(rows["RQ4"]["required"], 14)
        for row in self.read("comparisons"):
            self.assertEqual(bool(row["passed"]), row["criterion"] != "describe")
            self.assertEqual(bool(row["decline"]), "_step_" in row["contrast"])

    def test_scores_transitions_and_opportunities(self):
        for field in SUBJECTS:
            cases = [r for r in self.read("trajectories") if r["field"] == field]
            values = {int(r["generation"]): float(r["J"]) for r in cases if r["history"] in ("matched", "shared")}
            for row in cases:
                self.assertAlmostEqual(float(row["A"]), float(row["product"])-float(row["square"]))
                self.assertAlmostEqual(float(row["T"]), float(row["K"])-float(row["D"]))
            for start in (1, 3):
                shifts = [r for r in self.read("transitions") if r["field"] == field and int(r["previous"]) == start]
                self.assertEqual(sum(int(r["transitions"]) for r in shifts), 18)
                self.assertAlmostEqual(sum(float(r["saving"]) for r in shifts), values[start]-values[5])
            for row in self.read("errors"):
                self.assertEqual(bool(int(row["actions"])), bool(row["if_chosen"]))
                if row["opportunities"] and row["procedure"] == "J":
                    self.assertEqual(int(row["opportunities"]) % 9, 0)
