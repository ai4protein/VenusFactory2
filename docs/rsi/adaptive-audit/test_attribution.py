import unittest

import attribution as m
from test_hybrid_decisions import artificial
from test_reference_walk import questions

h, np = m.h, m.np


def simulated(n=3):
    original, grouped, ref, bank, choices = artificial(n)
    held = h.flow.Endpoint(questions(8645, n))
    combined, _, _ = h.compute(original, grouped, ref, bank, False)
    primary = m.o.assigned(choices, 0, ref, held, original)
    return [0, choices, grouped, original, combined, ref, held, primary]


class Decomposition(unittest.TestCase):
    def test_interactions(self):
        table = np.array([[4 + 2*(i & 1) + 5*bool(i & 2) + 9*(i == 7),
                           12 - 3*((i & 3) == 3)] for i in range(8)], dtype=np.int64)
        expected = np.array([[30, -9], [48, -9], [18, 0]])
        np.testing.assert_array_equal(m.from_orders(table), expected)
        np.testing.assert_array_equal(m.from_subsets(table), expected)

    def test_individual_sum(self):
        table = np.random.default_rng(807).integers(0, m.SCALE+1, (8, 700), dtype=np.int64)
        a = m.from_subsets(table)
        np.testing.assert_array_equal(a, m.from_orders(table))
        np.testing.assert_array_equal(a.sum(axis=0), 6*(table[-1]-table[0]))
        with self.assertRaises(ValueError):
            m.from_subsets(table.T)
        with self.assertRaises(ValueError):
            m.from_subsets(table.astype(float))

    def test_immediate_rank_and_tie(self):
        rec = np.zeros((1, 5, 14), dtype=np.int16)
        rec[..., 1:4] = (1, 2, 3)
        rec[:, 0, 3] = -1
        rec[..., 5:8] = [(9, 9, 0), (12, 1, 1), (5, 2, 1), (12, 12, 12), (3, 5, 3)]
        np.testing.assert_array_equal(m.immediate(rec), [[0, 1, 2, 0, 0]])
        np.testing.assert_array_equal(m.flat(rec), [[1, 0, 0, 1, 0]])
        rec[:, 0, 3] = 0
        with self.assertRaises(ValueError):
            m.immediate(rec)

    def test_four_cells(self):
        selected = np.zeros((1, 5, 14), dtype=np.int16)
        selected[..., 1:4] = (1, 2, 0)
        selected[..., 4] = np.arange(4, -1, -1)
        selected[..., 5:8] = [(3, 4, 1), (1, 1, 1), (1, 1, 1), (1, 2, 2), (2, 2, 2)]
        selected[..., 8] = [1, 1, 2, 2, 0]
        audit = selected.copy()
        audit[..., 8] = [2, 0, 0, 0, 0]
        first = selected.copy()
        first[..., 4] = np.arange(5)
        first[..., 5:8] = [(4, 4, 4), (1, 1, 1), (2, 3, 1), (1, 3, 4), (1, 1, 1)]
        first[..., 8] = [0, 0, 2, 1, 0]
        menu = np.array([[[50, 60, 30]]*5], dtype=np.int64)
        cells, score = m.acquisition(selected, first, audit, menu)
        self.assertEqual([v[0] for v in score], [230, 240, 230, 230])
        self.assertEqual([cells[i]["decisions"] for i in sorted(cells)], [1, 1, 1, 2])
        self.assertEqual(sum(v["interaction"] for v in cells.values()), -10)
        audit[0, 0, 4] = 7
        with self.assertRaises(ValueError):
            m.acquisition(selected, first, audit, menu)

    def test_disposition(self):
        args = simulated()
        audits, changes, chronology, values = m.measure(*args)
        self.assertEqual((len(audits), len(changes), len(chronology), len(values)), (72, 45, 45, 15))
        self.assertEqual(sum(v["decisions"] for v in chronology.values()), 45)
        for (arm, g), score in values.items():
            shares = [changes[arm, g, key][1] for key in h.LABELS]
            np.testing.assert_array_equal(sum(shares), 6*(score[7]-score[0]))
        args[4][7, 0, 2] = (args[4][7, 0, 2]+1) % 3
        with self.assertRaises(ValueError):
            m.measure(*args)


if __name__ == "__main__":
    unittest.main()
