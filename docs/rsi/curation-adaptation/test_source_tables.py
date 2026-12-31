"""Source summaries recover the pooled figures with the original journal weights."""
import copy
import unittest

from test_analysis_tables import material
from test_sealed_routes import random_trial
import source_tables as a


def group_data():
    return [["same", j % 49, "ProGene" if j % 49 < 7 else "DrugProt", j < 15] for j in range(108)] + [
        ["other", j % 55 + 49, "Genia", j < 5] for j in range(118)]


class Source(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.groups = group_data()
        cls.book = a.layout(cls.groups)
        _, (_, cls.joint, cls.means, _, cls.cells) = material()

    def test_counts(self):
        values = list(a.split(self.book, self.cells, self.joint))
        self.assertEqual(len(values), 192)
        self.assertEqual({(x[2], x[3], x[4]) for x in values if x[1] == "primary"},
                         {("Genia", 55, 118), ("ProGene", 7, 21), ("DrugProt", 42, 87)})
        for row in values:
            self.assertEqual(row[-3] / row[-2], row[-1])
        corrupted = copy.deepcopy(self.cells)
        corrupted["same"]["primary"][2][0][0] += 1
        with self.assertRaises(ValueError):
            list(a.split(self.book, corrupted, self.joint))

    def test_trajectories(self):
        import sealed_routes as r
        worker, pair, block = random_trial()
        idle = r.Block(((r.p.INITIAL, None, None, None, None, None),) * 3)
        def entry(test):
            return worker.evaluate(test, pair.support, pair.target.document).archive()

        cases = [entry(idle), entry(block)]
        source = ((j, cases[k // 6]) for k in range(12) for j in range(226))
        truth = dict.fromkeys(range(226), pair.target.mask)
        rows = list(a.trajectories(self.book, self.groups, range(226), source, truth, self.means))
        self.assertEqual(len(rows), 108)
        self.assertTrue(all(len(x) == 13 for x in rows))
        with self.assertRaises(ValueError):
            list(a.trajectories(self.book, self.groups, range(226), iter(()), truth, self.means))

    def test_mixed_or_missing(self):
        for j in range(4):
            rows = group_data()
            if j == 0:
                rows[0][2] = "DrugProt"
            if j == 1:
                rows.pop()
            if j == 2:
                rows[6][-1] = False
            if j == 3:
                rows[1][1] = 44
            with self.assertRaises(ValueError):
                a.layout(rows)


if __name__ == "__main__":
    unittest.main()
