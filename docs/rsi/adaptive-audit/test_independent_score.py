from collections import Counter
from copy import deepcopy
import unittest

import independent_score as other
import outcome_data as measurements
from test_outcome_data import dataset


class Reconstruct(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        offers, r, h, z = dataset(6)
        cls.args = (offers, 0, r, h, z)
        cls.results = measurements.assigned(*cls.args)

    def test_all(self):
        count = other.verify(*self.args, self.results)
        self.assertEqual(count["counts"], 33)
        self.assertEqual(count["actions"], 90)
        self.assertEqual(count["trajectories"], 6*3*6*len(measurements.COLUMNS))

    def test_tamper(self):
        for mode in ("judge", "native", "judge_shift", "draft", "ridge", "flat"):
            altered = deepcopy(self.results)
            altered[0]["rotated", mode, 5][3] += 1
            with self.assertRaises(ValueError):
                other.verify(*self.args, altered)
        altered = deepcopy(self.results)
        altered[1]["matched", "native", 3]["below"] += 1
        with self.assertRaises(ValueError):
            other.verify(*self.args, altered)

    def test_best(self):
        v = Counter()
        other.grade(v, (1, 2, 1), {0: 8, 1: 19, 2: 17}, 2, False)
        self.assertEqual(v["restore_helped"], 1)
        self.assertEqual(v["restore_suboptimal"], 1)
        self.assertEqual(v["restore_harmed"], 0)
        self.assertEqual(v["disjoint_errors"], 1)
        self.assertEqual(v["gain_total"], 9)
        self.assertEqual(v["loss_total"], 2)


if __name__ == "__main__":
    unittest.main()
