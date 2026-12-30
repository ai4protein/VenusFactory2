from unittest.mock import patch
import unittest

import numpy as np

import rank_data as d
import verify_rank as r
from test_decision_tracks import fixture
from test_reference_walk import questions


class RankingCheck(unittest.TestCase):
    def test_unscaled_ridge(self):
        for size in (3, 10, 24):
            x, y = d.split(questions(2019, size), "held")
            self.assertEqual(d.ridge(x, y).terms, r.exact_ridge(x, y))

    def test_ties_and_order(self):
        matrix = np.zeros((1, 12, 12), dtype=np.int64)
        matrix[:, 7:10, 1] = 1_000_000
        rule = d.p.Polynomial.parse("rank", "1bb")
        test = r.ordered(rule, matrix)
        self.assertEqual(test.tolist()[0], [4, 5, 6, 7, 8, 9, 10, 1, 2, 3, 11, 12])
        self.assertEqual(d.ranking(rule, matrix).tolist(), test.tolist())

    def test_full_replay(self):
        arms, ref, bank = fixture()
        info = r.support(arms, ref, questions(95, 3), questions(101, 3), bank)
        self.assertEqual(info["audit"]["questions"], 36)
        self.assertEqual(info["delay"]["questions"], 15)
        held = questions(102, 3)
        outcome = r.terminal(arms, ref, held, d.Endpoint(held))
        self.assertEqual(outcome["questions"], 36)
        self.assertEqual(outcome["functions"], info["audit"]["functions"])

    def test_detect_wrong_prior(self):
        arms, ref, bank = fixture()
        with patch.object(ref, "prior", return_value=-10):
            with self.assertRaises(ValueError):
                r.support(arms, ref, questions(95, 3), questions(101, 3), bank)


if __name__ == "__main__":
    unittest.main()
