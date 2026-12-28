import unittest
from itertools import permutations
from random import Random

from mixing import PARTS, allocate, combinations, Program


class Mixing(unittest.TestCase):
    def test_labels(self):
        p = Program(dict(sample=1, edit="j", gate="g"))
        q = Program(dict(sample="u", edit="l", gate=0))
        rows = combinations(p,q)
        self.assertEqual(rows[0],p)
        self.assertEqual(rows[7],q)
        self.assertEqual(rows[5].export(),dict(sample="u", edit="j", gate=0))
        self.assertEqual(len(set(rows)),8)

    def test_orders(self):
        rng = Random(6)
        for _ in range(100):
            hits = [rng.randrange(9) for _ in range(8)]
            change = dict.fromkeys(PARTS, 0)
            for order in permutations(range(3)):
                menu = 0
                for j in order:
                    new = menu + (1 << j)
                    change[PARTS[j]] += hits[new] - hits[menu]
                    menu = new
            self.assertEqual(allocate(hits), change)

    def test_symmetric(self):
        self.assertEqual(allocate([0]*7 + [3]), dict.fromkeys(PARTS,6))
        self.assertEqual(allocate([1,0]*4), dict(sample=-6,edit=0,gate=0))
