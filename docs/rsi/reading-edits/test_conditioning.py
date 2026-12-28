from fractions import Fraction
from itertools import product
import unittest

from conditioning import controls, inputs, PAIRS
from verify_tables import verify


class Identity(unittest.TestCase):
    def test_conditional_expectation_for_every_flag_pattern(self):
        for y in product((0, 1), repeat=8):
            for s in range(3):
                sets = [(i,j) for i,j in PAIRS if y[i]+y[j] == s]
                if not sets:
                    continue
                observations = [controls(y, selected) for selected in sets]
                avg = tuple(sum(row)/len(sets) for row in zip(*(v[0] for v in observations)))
                self.assertEqual(sum(avg), Fraction(0))
                for actual, expected in observations:
                    self.assertEqual(sum(actual), Fraction(0))
                    self.assertEqual(expected, avg)

    def test_numerical_reconciliation(self):
        verify(*inputs())

    def test_wrong_choice(self):
        data, selections, report = inputs()
        selections[0][0]["paired"][0]["choice"] = "01"
        with self.assertRaises(ValueError):
            verify(data, selections, report)

    def test_invalid_comparison(self):
        data, selections, report = inputs()
        report["results"]["checks"]["strength"] = True
        with self.assertRaises(ValueError):
            verify(data, selections, report)
