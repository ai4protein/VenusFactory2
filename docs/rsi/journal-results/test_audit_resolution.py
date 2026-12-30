"""Examples in which another question changes, preserves or removes a preference."""
import unittest

import audit_resolution as a


class EvidenceChecks(unittest.TestCase):
    def test_discrimination(self):
        for k in (1, 2, 3, 4):
            row = a.method_status([[0, 100, 10**6, 40], [0, 200, 10**6, 0]], k)
            self.assertEqual(row["uniform"], int(k == 1 or k == 3))
            self.assertEqual(row["perfect"], int(k == 3))

    def test_causes(self):
        x = [[0], [0], [2]]
        self.assertEqual(a.flat_reason([[1]]*3, [[0], [2]], 1), "all_methods")
        self.assertEqual(a.flat_reason(x, [[0], [1]], 1), "same_results")
        self.assertEqual(a.flat_reason(x, [[0, 2], [2, 0]], 1), "offsets")
        self.assertEqual(a.flat_reason(x, [[0, 2], [0, 0]], 1), "rounding")

    def test_no_future_observations_and_pairing(self):
        a0 = [(10,)*4, (10,)*4, (500,)*4]
        a1 = [(9,)*4, (11,)*4, (0,)*4]
        a2 = [(12,)*4, (11,)*4, (0,)*4]
        ids = {"keep": 0, "install": 2, "restore": 1}
        y = a.pool([a0, a1, a2], ids, 1, 2)
        self.assertEqual(y, {"keep": 0, "install": 2, "restore": 0})
        for seq in (a0, a1, a2):
            seq[2] = (0,)*4
        self.assertEqual(y, a.pool([a0, a1, a2], ids, 1, 2))

    def test_flat_not_a_compulsory_retention(self):
        scores = [2, 4]
        rows = [[(0,)*4]]*2
        c = a.counts([[0]], [[0], [0]], rows, scores, [0, None, "failed", 0, None], 1)
        self.assertEqual((c["legal"], c["single_flat"], c["errors_flat"]), (0, 0, 0))

    def test_changed_winner(self):
        sheets = [[(0,)*4]*2, [(20,)*4, (0,)*4], [(10,)*4, (1,)*4]]
        v = a.counts([[0]], [[0]]*3, sheets, [1, 4, 2], [1, 0, "keep", 1, [0, 0, 0]], 2)
        self.assertEqual((v["single"], v["prefix"], v["native"]), (2, 4, 4))
        self.assertEqual((v["wins_single"], v["equal_native"], v["changed_native"]), (1, 1, 0))


if __name__ == "__main__":
    unittest.main()
