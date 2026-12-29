"""Synthetic subgroup definitions and denominators."""

import unittest
import eval_strata as s


class IdentityTests(unittest.TestCase):
    def test_which_year_counts(self):
        self.assertEqual(s.tags("key", {"other"}, [2001, 2003], [2004, 2006]), (0, 0))
        self.assertEqual(s.tags("key", {"key"}, [2002, 2001], [2005, 2002]), (1, 1))
        with self.assertRaises(ValueError):
            s.tags("key", {"key"}, [2004], [2003])

    def test_unknown_flags_and_size(self):
        for flags in ([[1, 1]], [[True, 0], [1, 0]], [[1, 2], [0, 0]]):
            with self.assertRaises(ValueError):
                s.partition(flags, [10, 11])

    def test_disjoint_and_empty_intersection(self):
        ids = [20, 30, 40]
        groups = s.partition([(0, 1), (1, 0), (1, 1)], ids)
        self.assertEqual(groups["first_seen"], [20])
        self.assertEqual(groups["strict_year"], [30])
        points = [[{"a": x, "successor/authority": x * 3} for x in (1, -2, 0)] for _ in range(8)]
        result = s.summarize(points, groups, ids)
        self.assertEqual(result["first_seen_strict_year"], {"n": 0, "effects": None})
        a = result["previous"]["effects"]
        self.assertEqual(a["a"]["numerator"], -16)
        self.assertEqual(a["successor/authority"]["denominator"], 3 * a["a"]["denominator"])
        self.assertEqual(a["a"]["zero_units"], 1)
        self.assertEqual(a["a"]["negative_units"], 1)
        groups["strict_year"].append(20)
        with self.assertRaises(ValueError):
            s.summarize(points, groups, ids)
