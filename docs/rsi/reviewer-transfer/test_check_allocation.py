"""Independent exhaustive and synthetic checks of the allocation certificate."""

from itertools import product
from random import Random
import unittest

from check_allocation import check


TIES = [(0, 0, 0)] * 9
PRIMARY = (7, 1, 1)
FIRST = (0,) * 7 + (1, 2)


class AllocationTests(unittest.TestCase):
    def test_every_assignment_against_enumeration(self):
        # One pass finds all 55 quota-specific optima, keeping the first
        # maximizer encountered in natural tuple order.
        rng = Random(27103)
        scores = [tuple(rng.randrange(-3, 4) for _ in range(3)) for _ in range(9)]
        winners = {}
        for v in product(range(3), repeat=9):
            counts = (v.count(0), v.count(1), v.count(2))
            total = sum(row[k] for row, k in zip(scores, v))
            if counts not in winners or total > winners[counts][0]:
                winners[counts] = total, v
        self.assertEqual(len(winners), 55)
        for v in product(range(3), repeat=9):
            counts = (v.count(0), v.count(1), v.count(2))
            if v == winners[counts][1]:
                self.assertIsNone(check(scores, v, counts))
            else:
                with self.assertRaises(ValueError):
                    check(scores, v, counts)

    def test_three_way_changes_only(self):
        # Every pairwise swap is strictly worse in both examples.
        for a, b in ((1, 2), (2, 1)):
            scores = [(0, -99, -99)] * 6
            for i, j in ((0, a), (a, b), (b, 0)):
                scores.append(tuple(0 if k == i else 2 if k == j else -5 for k in range(3)))
            with self.assertRaises(ValueError):
                check(scores, [0] * 7 + [a, b], PRIMARY)
            self.assertIsNone(check(scores, [0] * 6 + [a, b, 0], PRIMARY))

    def test_lexicographic_ties_and_zero_quotas(self):
        self.assertIsNone(check(tuple(TIES), list(FIRST), PRIMARY))
        with self.assertRaises(ValueError):
            check(TIES, FIRST[:-2] + (2, 1), PRIMARY)
        self.assertIsNone(check(TIES, [1] * 5 + [2] * 4, (0, 5, 4)))
        with self.assertRaises(ValueError):
            check(TIES, [2] * 4 + [1] * 5, (0, 5, 4))
        self.assertIsNone(check([(99, 2, -42)] * 9, (2,) * 9, (0, 0, 9)))

    def test_large_integer_and_one_unit_priority(self):
        huge = 10 ** 500
        for n in (huge, -huge):
            scores = [(n, n, n + 1)] + [(n, n, n)] * 8
            self.assertIsNone(check(scores, (2,) + (0,) * 7 + (1,), PRIMARY))
            with self.assertRaises(ValueError):
                check(scores, FIRST, PRIMARY)
        mixed = [(huge, -huge, -huge)] * 7 + [(-huge, huge, 0), (-huge, 0, huge)]
        self.assertIsNone(check(mixed, FIRST, PRIMARY))

    def test_invalid_shapes_types_and_counts(self):
        for rows in (None, TIES[1:], TIES * 2, TIES[:8] + [[0, 0, 0]],
                     [(0, 1)] * 9, [(0, False, 2)] * 9, [(0, 0, 1.0)] * 9):
            with self.assertRaises(ValueError):
                check(rows, FIRST, PRIMARY)
        for actions in (None, FIRST[1:], (0,) * 9, FIRST[:-1] + (-1,),
                        FIRST[:-1] + (3,), (False,) + FIRST[1:], (0.0,) + FIRST[1:]):
            with self.assertRaises(ValueError):
                check(TIES, actions, PRIMARY)
        for counts in (None, [7, 1, 1], (7, 2), (7, 1, 0), (10, 0, -1),
                       (7, True, 1), (7.0, 1, 1)):
            with self.assertRaises(ValueError):
                check(TIES, FIRST, counts)


if __name__ == "__main__":
    unittest.main()
