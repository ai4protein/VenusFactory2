"""Check two forms of numerical readback using public-style cells from invented examples."""
import csv
from copy import deepcopy
import io
import json
from unittest import TestCase

import alert_readback as review
import alert_summary as output
import alert_aggregate as agg
from test_alert_aggregate import fake_months
from source import SUBJECTS


class Public(TestCase):
    @classmethod
    def setUpClass(cls):
        sample = fake_months()
        report = output.report(sample, 127)
        selected = SUBJECTS[0]
        cls.records = {}
        cls.series = sample[selected]
        cls.table, cls.switches = agg.total(cls.series)
        for name, value in report.items():
            if name.endswith(".csv"):
                read = csv.DictReader(io.StringIO(value.decode("ascii")))
                cls.records[name] = [r for r in read if r["field"] == selected]
            else:
                cls.tests = json.loads(value)["subjects"][selected]

    def test_trajectory_and_fixed(self):
        data = deepcopy(self.records["trajectories.csv"])
        fixed = self.records["baselines.csv"]
        review.verify_series(data, fixed, self.table)
        data[0]["T"] = "7.00"
        self.assertRaises(ValueError, review.verify_series, data, fixed, self.table)

    def test_counts_costs_and_means(self):
        rows = deepcopy(self.records["errors.csv"])
        transitions = deepcopy(self.records["transitions.csv"])
        review.verify_errors(rows, transitions, self.table, self.switches)
        rows[0]["per_target"] = "2.0"
        self.assertRaises(ValueError, review.verify_errors, rows, transitions, self.table, self.switches)
        transitions[1]["saving"] = "0.52"
        self.assertRaises(ValueError, review.verify_errors, self.records["errors.csv"],
                          transitions, self.table, self.switches)

    def test_one_positive_contrast_cannot_replace_the_joint_rule(self):
        rows = self.records["comparisons.csv"]
        review.verify_contrasts(rows, self.series, self.table, self.tests)
        opening = deepcopy(self.tests)
        opening["RQ3"]["supported"] = True
        self.assertRaises(ValueError, review.verify_contrasts, rows, self.series, self.table, opening)

    def test_denominator_and_rounding(self):
        data = deepcopy(self.records["comparisons.csv"])
        data[0]["drop_month_low"] = "100.0"
        self.assertRaises(ValueError, review.verify_contrasts, data, self.series, self.table, self.tests)
