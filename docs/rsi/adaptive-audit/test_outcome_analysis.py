import csv
from io import StringIO
import json
import unittest

import outcome_analysis as analysis
import outcome_data as out
from test_outcome_data import dataset


def rows(raw):
    return list(csv.DictReader(StringIO(raw.decode("utf-8"))))


class Score(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        assignments, ref, held, trace = dataset(5)
        cls.measure = out.assigned(assignments, 0, ref, held, trace)
        cls.merged = out.assemble([cls.measure]*12)[0]

    def test_aggregate(self):
        files, info, d = analysis.full_analysis([self.measure]*12, [True]*5, [False]*5)
        self.assertEqual(set(files), set(analysis.EXHIBITS))
        self.assertEqual(info["cells"], 34*12*5)
        self.assertEqual(info["resamples"], 5100000)
        self.assertEqual(info["deletions"], 34*17)
        self.assertEqual(len(rows(files["writer_trajectories.csv"])), 216)
        self.assertEqual(len(rows(files["comparisons.csv"])), 34)
        self.assertEqual(json.loads(files["estimates.json"]), d)
        self.assertEqual(len(rows(files["decomposition.csv"])), 105)
        self.assertEqual(len(rows(files["opportunities.csv"])), 33)

    def test_direct_units(self):
        r = rows(analysis.population(self.merged, 5))
        self.assertEqual(len(r), 18)
        for v in r:
            h, g = v["history"], int(v["generation"])
            n = float(v["benefit"])
            self.assertAlmostEqual(n, float(v["judge"])-float(v["judge_empty"]), places=7)
            v0 = self.merged[h, "native", g]
            self.assertAlmostEqual(float(v["native"]), v0.sum()/(1663200*60), places=7)

    def test_empty_strata(self):
        report = rows(analysis.strata(self.merged, [True]*5, [False]*5))
        self.assertEqual(len(report), 90)
        for result in report:
            if result["stratum"] in ("outside", "strict", "outside_strict"):
                self.assertEqual(result["journals"], "0")
                self.assertEqual(result["draft"], "")
            else:
                self.assertEqual(result["journals"], "5")
                self.assertGreater(float(result["native"]), 0)

    def test_change_telescope(self):
        values, _, moves = out.assemble([self.measure]*12)
        n = rows(out.change_table(values, moves))
        for arm in analysis.statistics.GROUPS:
            shifts = [z for z in n if z["history"] == arm and z["series"] == "native"]
            total = sum(int(z["net_units"]) for z in shifts if z["action"] == "all")
            parts = sum(int(z["net_units"]) for z in shifts if z["action"] != "all")
            self.assertEqual(total, parts)
            self.assertEqual(total, int((values[arm, "native", 5]-values[arm, "native", 0]).sum()))


if __name__ == "__main__":
    unittest.main()
