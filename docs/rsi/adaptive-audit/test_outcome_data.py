"""Failure categories, exact trajectory denominators and missing offers."""
import csv
from io import StringIO
import unittest

import outcome_data as m
from test_decision_tracks import fixture
from test_reference_walk import questions

np, t = m.np, m.tracks


def dataset(n=4):
    args = fixture(n)
    drafts, ref, bank = args
    held = m.d.Endpoint(questions(530, n))
    records = t.generate(0, *args)
    return drafts, ref, held, records


def parse(data):
    return list(csv.DictReader(StringIO(data.decode("utf-8"))))


class MeasuredData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.drafts, cls.ref, cls.held, cls.records = dataset()
        cls.result = m.assigned(cls.drafts, 0, cls.ref, cls.held, cls.records)

    def test_single_step(self):
        out, counts, actions = self.result
        for h in m.tests.GROUPS:
            for g in range(1, 6):
                delta = out[h, "native", g] - out[h, "native", g-1]
                self.assertTrue((delta[actions[h, g] == 0] == 0).all())
                self.assertEqual(len(actions[h, g]), 4)
                actions_g = counts[h, "native", g]
                self.assertEqual(int(delta.sum()), 5*(actions_g["gain_total"]-actions_g["harm_total"]))
                self.assertEqual(actions_g["decisions"], 4)
                self.assertEqual(counts[h, "judge", g]["decisions"], 20)
                if self.drafts[0, h][g-1] is None:
                    self.assertEqual(actions_g["invalid"], 4)
            self.assertEqual(out[h, "native", 0].tolist(), out[h, "draft", 0].tolist())

    def test_records(self):
        records = parse(m.cells(0, self.result[0], [True]*4, [False]*4))
        self.assertEqual(len(records), 72)
        self.assertTrue(all(int(row["native"]) <= m.tests.SCALE for row in records))
        values, counts, actions = m.assemble([self.result]*12)
        levels = parse(m.opportunity_table(counts))
        self.assertEqual(len(levels), 33)
        report = parse(m.change_table(values, actions))
        self.assertEqual(len(report), 105)
        for row in report:
            self.assertEqual(int(row["positive_units"])+int(row["negative_units"]), int(row["net_units"]))
            if row["action"] == "keep":
                self.assertEqual(int(row["positive_units"]), 0)
                self.assertEqual(int(row["negative_units"]), 0)
        self.assertEqual(m.tests.paired(values).shape, (34, 12, 4))

    def test_failure_classes(self):
        # Four suboptimal decisions under different immediate information.
        labels = np.array([[[22, 32, 12]], [[22, 32, 12]], [[22, 32, 12]], [[22, 32, 12]]])
        record = np.zeros((4, 1, 14), dtype=np.int16)
        record[:, 0, 5:8] = [[1, 1, 1], [1, 2, 2], [1, 1, 2], [1, 1, 2]]
        record[:, 0, 8] = [0, 2, 0, 2]
        counts = m.diagnostics(labels, record, False)
        self.assertEqual(counts["below"], 4)
        self.assertEqual(counts["keep_missed"], 2)
        self.assertEqual(counts["restore_harmed"], 2)
        for code in ("flat_errors", "disjoint_errors", "tie_errors", "departures"):
            self.assertEqual(counts[code], 1)
        self.assertEqual(counts["offer_best_alone"], 4)

    def test_no_change(self):
        labels = np.array([[[103, -1, -1]]])
        record = np.zeros((1, 1, 14), dtype=np.int16)
        record[0, 0, 5] = 12
        counts = m.diagnostics(labels, record, True)
        self.assertEqual(counts["offers"], 0)
        self.assertEqual(counts["invalid"], 1)
        self.assertEqual(counts["below"], 0)
        self.assertEqual(counts["immediate_flat"], 0)
        self.assertEqual(counts["terminal_varies"], 0)


if __name__ == "__main__":
    unittest.main()
