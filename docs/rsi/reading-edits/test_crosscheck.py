"""Synthetic arithmetic and order checks for the independent rank update."""

from copy import deepcopy
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import unittest


_spec = spec_from_file_location("_local_crosscheck", Path(__file__).with_name("crosscheck.py"))
_reference = module_from_spec(_spec)
_spec.loader.exec_module(_reference)
pick, revise = _reference.pick, _reference.revise


PARENT = [120, 0, 0, 0, 0, 0]
DOWN = list(reversed(range(8)))
UP = list(range(8))


def _pool(positives, columns=(DOWN, UP, UP, UP, UP, UP)):
    return [[column[i] for column in columns] + [int(i in positives)] for i in range(8)]


class TestCrosscheck(unittest.TestCase):
    def test_pick_stable_ties_and_rank_order(self):
        rows = [r[:6] for r in _pool([])]
        self.assertEqual(pick(rows, [60, 60, 0, 0, 0, 0]), [0, 1])
        self.assertEqual(pick(rows, [59, 61, 0, 0, 0, 0]), [7, 6])

    def test_no_repair_and_cancellation(self):
        # With a single miss in row 7 credit is -2 for DOWN and +2 for UP.
        # The second pool supplies exactly the opposite evidence.
        first, second = _pool([0, 7]), _pool([1, 2])
        self.assertEqual(revise([first], PARENT), [60, 12, 12, 12, 12, 12])
        self.assertEqual(revise([first, second], PARENT), PARENT)
        self.assertEqual(revise([_pool([0, 1, 7]), _pool([0])], PARENT), PARENT)

    def test_equal_remainders(self):
        # All quotas end in one half. Columns 0 through 2 receive the extras.
        weights = [115, 1, 1, 1, 1, 1]
        self.assertEqual(revise([_pool([0, 7])], weights), [58, 13, 13, 12, 12, 12])

    def test_unequal_fractional_credit(self):
        columns = [DOWN, UP, [0, 1, 2, 3, 4, 5, 7, 6],
                   [0, 2, 1, 3, 4, 5, 6, 7], DOWN, DOWN]
        # Positive credits 2, 1 and 5/3 yield 180/7, 90/7 and 150/7.
        self.assertEqual(revise([_pool([0, 7], columns)], PARENT), [60, 26, 13, 21, 0, 0])

    def test_permutation_advances_even_on_uncorrectable_pool(self):
        history = [_pool([]), _pool([0, 7])]
        before = deepcopy(history)
        # After shuffling both constant groups in pool one, seed 2 leaves
        # selected labels intact and sends the miss from row 7 to row 2.
        self.assertEqual(revise(history, PARENT, "permuted", 2), PARENT)
        self.assertEqual(revise(history[1:], PARENT, "permuted", 2),
                         [60, 12, 12, 12, 12, 12])
        self.assertEqual(revise(history, PARENT, "self", 2), [60, 12, 12, 12, 12, 12])
        self.assertEqual(history, before)

    def test_permutation_follows_source_indices(self):
        column = [3, 4, 1, 6, 0, 2, 7, 5]
        pool = _pool([0, 1, 6], [column, UP, DOWN, UP, DOWN, UP])
        # Selected rows are 6 then 3 by score. In original row order, the
        # seed-9 outside donors are 1, 4, 0, 7, 2, 5 for 0, 1, 2, 4, 5, 7.
        changed = deepcopy(pool)
        for i, row in enumerate(changed):
            row[-1] = int(i in [0, 2, 6])
        self.assertEqual(revise([pool], PARENT, "permuted", 9), revise([changed], PARENT))


if __name__ == "__main__":
    unittest.main()
