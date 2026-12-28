"""Enumerate small experiments without using the analysis recurrence."""

from fractions import Fraction as F
from itertools import product
from math import comb, prod
from unittest import TestCase

from sensitivity import SIZE, TARGET, boundary, dilution, enough, envelope, slots


def enumerate_experiment(n, w, l):
    # Allocate the conditional level directly to all possible sign strings.
    rules = {}
    for m in range(n+1):
        strings = list(product((-1, 1), repeat=m))
        budget = SIZE*len(strings)
        for distance in sorted({abs(sum(s)) for s in strings}, reverse=True):
            ties = sum(abs(sum(s)) == distance for s in strings)
            rules[m, distance] = min(1, budget/ties)
            budget -= rules[m, distance]*ties
    weight = {-1:l, 0:1000-w-l, 1:w}
    return sum(rules[sum(map(abs, s)), abs(sum(s))]*prod(weight[x] for x in s)
               for s in product((-1, 0, 1), repeat=n))/1000**n


class AllocationTests(TestCase):
    def test_year_bounds(self):
        for sizes in product((1, 7, 8, 9, 24), repeat=5):
            best = max(min(sum(sizes[:i]), sum(sizes[i:j]), sum(sizes[j:]))//8
                       for i in range(1, 4) for j in range(i+1, 5))
            self.assertEqual(slots(list(enumerate(sizes))), best)
        self.assertEqual(slots([(1, 999)]), 0)

    def test_invalid(self):
        for data in ([], [(1, 1), (1, 1)], [(2, 1), (1, 1)], [(0, 0)], [(1, True)]):
            with self.assertRaises(ValueError):
                slots(data)
        for bad in (0, 51, 1.0, True):
            with self.assertRaises(ValueError):
                enough([bad], True)

    def test_count_signs(self):
        ks = [1, 7, 50, 1, 10, 5, 35, 3, 9]
        for single in (True, False):
            probs = [F(k, 50) if single else 1-F(49, 50)**k for k in ks]
            prob = sum(prod(p if b else 1-p for b,p in zip(s, probs))
                       for s in product((0, 1), repeat=len(ks)) if sum(s) >= 8)
            self.assertEqual(enough(ks, single), prob)
        self.assertEqual(enough([50]*7, True), 0)
        self.assertEqual(enough([50]*8, True), 1)

    def test_weak_mean(self):
        for loss in (1, 2):
            r = F(1, 50*loss+1)
            self.assertEqual((1-r)/50-r*loss, 0)
            info = dilution(123, loss)
            n = info["necessary"]
            self.assertEqual(float(SIZE/(1-r)**123), info["upper"])
            self.assertLess(SIZE, TARGET*(1-r)**(n-1))
            self.assertGreaterEqual(SIZE, TARGET*(1-r)**n)


class SignTests(TestCase):
    def test_small_experiments(self):
        for n in (0, 3, 8, 9):
            for w, l in ((20, 0), (50, 30), (425, 575), (1000, 0)):
                self.assertEqual(envelope(n,w,l), enumerate_experiment(n,w,l))
                self.assertEqual(envelope(n,w,l), envelope(n,l,w))

    def test_level(self):
        for m in range(891):
            j, left, cost = boundary(m)
            self.assertTrue(0 < left <= cost)
            self.assertEqual(cost, 80*comb(m,j)*(1 if 2*j == m else 2))
            # For long tails the big integer check is cheaper using consecutive coefficients.
            outside = 0
            coefficient = 1
            for i in range(j):
                outside += coefficient
                coefficient = coefficient*(m-i)//(i+1)
            self.assertEqual((1 << m), 160*outside + left)
        for w in (0, 7, 500):
            self.assertEqual(envelope(60, w, w), SIZE)

    def test_all_active(self):
        for m in (0, 1, 7, 8, 9, 18, 52):
            self.assertEqual(envelope(m,1000,0), min(1, SIZE*2**max(m-1,0)))

    def test_invalid(self):
        for args in ((1, 501, 500), (3, 80, -1), (True, 0, 0), (-1, 0, 0)):
            with self.assertRaises(ValueError):
                envelope(*args)
        for x in (True, -1, 1001, 1.0):
            with self.assertRaises(ValueError):
                boundary(x)
