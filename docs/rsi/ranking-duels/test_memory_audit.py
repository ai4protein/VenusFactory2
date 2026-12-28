import unittest
from fractions import Fraction as Q
import memory_audit as a


class TestMemoryAudit(unittest.TestCase):
    def test_interaction(self):
        self.assertEqual(a.attribute([(3, 1), (4, 3), (5, 2), (8, 3)]),
                         [[2, Q(3, 2)], [3, Q(1, 2)]])
        self.assertEqual(a.attribute([(0, 0)]), [])
        with self.assertRaises(ValueError):
            a.attribute([(0, 0)]*3)

    def test_histogram(self):
        sample = dict(permutations=[(("a",), (3, 5)), (("b",), (1, 0))], subsets=[(2, 2)])
        self.assertEqual(a.distribution([sample, sample], 0),
                         dict(observed=4, frequencies=[(2, 1), (4, 2), (6, 1)], size=4, at_least=3))

    def test_opening_missing_outcomes(self):
        r = dict(eligible={"H":0, "R":1, "A":2}, compare="R", choice="H", probe=False)
        pool = [[0]*6+[x] for x in (1, 0, 1)]
        y = a.coverage([r, r], [pool, pool])
        self.assertEqual(y["observed"]["H"], [0, 0, 0])
        self.assertEqual(y["chosen"]["H"], [2, 2, 0])
        self.assertEqual(y["menu"]["H"], [4, 2, 0])
        self.assertEqual(y["menu"]["R"], [2, 0, 1])
        self.assertEqual(y["menu"]["A"], [2, 0, 0])
