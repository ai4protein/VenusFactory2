"""Check the fixed-count decomposition without any study observations."""
from fractions import Fraction
from itertools import permutations
import unittest

from diagnostics.targeting import component, sum_block, summarize
from menu import Case, DEN


class Targeting(unittest.TestCase):
    def test_all_permutations(self):
        costs = [(2, 5, 1), (9, 3, 1), (1, 0, 7), (4, 8, 2)]
        actions = [0, 2, 1, 1]
        sums = [sum(row[i] for row, i in zip(costs, p)) for p in permutations(actions)]
        self.assertEqual(sum_block(list(zip(costs, actions))),
                         (16, Fraction(sum(sums), len(sums)), 11))

    def test_condition_on_shifts(self):
        a = Case((0,) * 6 + (1, 0, 0, 0), (DEN, 0, DEN))
        b = Case((0,) * 10, (0, 0, 0))
        actions = [[1], [0]]
        self.assertEqual(component([[[a], [b]]], actions, False), (2500, 2500, 5000))
        self.assertEqual(component([[[a], [b]]], actions, True), (5000, 0, 5000))
        self.assertEqual(component([[[a]], [[b]]], actions, False), (5000, 0, 5000))

    def test_separate_menus_and_reversal(self):
        a = Case((0,) * 10, (DEN, DEN, 0))
        b = Case((0,) * 10, (0, 0, DEN))
        self.assertEqual(component([[[a, b]]], [[2, 0]], False), (5000, 0, 5000))
        good = component([[[a], [b]]], [[2], [0]], False)
        poor = component([[[a], [b]]], [[0], [2]], False)
        self.assertEqual(good, (0, 5000, 5000))
        self.assertEqual(poor, (0, -5000, -5000))
        self.assertEqual(summarize([good, poor])["timing"], 0)
