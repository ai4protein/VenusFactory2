from unittest import TestCase
from bounds import inventory


def episode(w,optimal):
    def row(j):
        return [0 if i==j else 1000 for i in range(3)]+[0]
    return [row(w)]*4+[row(optimal)]*8


class Ceiling(TestCase):
    def test_role_inversion(self):
        groups = [[episode(0,2),episode(1,1),episode(2,0)]]
        report = inventory(groups)
        self.assertEqual(report["winner_map"],[2,1,0])
        self.assertEqual(report["all_maps"]["210"],0)
        self.assertAlmostEqual(report["best_constant"],2000/3)
        self.assertEqual(report["extra_room"],0)
        self.assertEqual(len(report["all_maps"]),27)

    def test_weighting_and_missed_room(self):
        groups = [[episode(0,1),episode(0,1),episode(0,1)],
                  [episode(0,0)],[episode(1,0),episode(2,0)]]
        report = inventory(groups)
        self.assertEqual(report["winner_map"],[0,0,0])
        self.assertEqual(report["winner_room"],0)
        self.assertAlmostEqual(report["extra_room"],1000/3)
        self.assertEqual(report["cells"][0]["adopt"],0)
        self.assertEqual(report["cells"][0]["count"],4)

    def test_missing_state(self):
        with self.assertRaises(ValueError):
            inventory([[episode(0,1)]])
