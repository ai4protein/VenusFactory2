from fractions import Fraction as Q
import unittest

from decompose import split


class Effects(unittest.TestCase):
    def test_unaffected(self):
        r = split({k:Q(11) for k in range(8)})
        self.assertFalse(any(r.values()))

    def test_linear(self):
        row = split({k:Q(k,7) for k in range(8)})
        self.assertEqual(row,dict(update=Q(1,7),entry=Q(2,7),keep=Q(4,7),change=Q(1)))

    def test_interaction(self):
        row = split({k:Q(-1 if k&3==3 else 0) for k in range(8)})
        self.assertEqual(row,dict(update=Q(-1,2),entry=Q(-1,2),keep=Q(),change=Q(-1)))

    def test_missing_cell(self):
        with self.assertRaises(ValueError):
            split({k:Q() for k in range(7)})
