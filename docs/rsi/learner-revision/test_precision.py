"""Counterexamples to treating paths, groups or reused cells as replicates."""
from fractions import Fraction as Q
import unittest

from precision import crossed, planning


class Units(unittest.TestCase):
    def test_single_path(self):
        s = crossed([[1,1],[4,4]])
        self.assertEqual(s["ss"],dict(path="9",group="0",residual="0",total="9"))
        self.assertEqual(s["omit_path"],["1","4"])
        self.assertEqual(s["omit_group"],["5/2","5/2"])

    def test_interaction(self):
        s = crossed([[-1,1],[1,-1]])
        self.assertEqual(s["ss"]["total"],s["ss"]["residual"])
        self.assertEqual(s["negative"],s["positive"])

    def test_ties_and_group(self):
        self.assertEqual(crossed([[Q(0)]*2]*3)["ties"],6)
        s = crossed([[2,3]]*4)
        self.assertEqual(s["ss"]["group"],s["ss"]["total"])

    def test_reject_fragments(self):
        for x in ([[0],[1]],[[1,2]],[[1,2],[2,3,4]]):
            with self.assertRaises(ValueError):
                crossed(x)

    def test_assessments(self):
        for k,v in planning().items():
            expected = 106 if k=="journal" else 17
            ratio = (max(r["se"] for r in v["panels"])*3.242/float(Q(v["distance"])))**2
            for size,key in ((expected,"units"),(12,"paths")):
                self.assertTrue(v[key]-1 < size*ratio <= v[key])
