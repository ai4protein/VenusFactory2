"""Hand-computed synthetic leave-one-out checks. No stored observations."""

import unittest

from check_folds import verify


P = 6_000_000
ZERO = (0,) * 48
HALF = (P // 2,) * 48
FLAT = (ZERO,) * 3
LABELS = ((0,) * 4,) * 2
EMPTY = ((0,) * 10,) * 4


class FoldTests(unittest.TestCase):
    def test_ties_and_sub_millionth_win(self):
        self.assertIsNone(verify(FLAT, FLAT, LABELS, EMPTY))
        # The positive difference is tiny but counts at full precision.
        audit = ((1,) * 48, ZERO, (1,) * 48)
        win = (0, 0, 0, 0, 1_000_000, 0, 0, 0, 0, 0)
        verify(audit, FLAT, LABELS, (win,) * 4)
        with self.assertRaises(ValueError):
            verify(audit, FLAT, LABELS, EMPTY)

    def test_paired_sem_and_all_four_future_articles(self):
        # Each challenger has gains 1/4 and -3/4. In any three cases
        # the sample SD is sqrt(1/3), so the standard error is 1/3.
        audit = (HALF, ZERO, (P,) * 48)
        labels = ((0, 0, 1, 1),) * 2
        future = (HALF, (P, P//2, P//2, P//2)*12, (P//2, P//2, P//2, 0)*12)
        shifts = (250000, 250000, 125000, -125000)
        x = (-416667, -83333, 333333, 333333, 333333, 666667) + shifts
        y = (-83333, -416667, 333333, 333333, 666667, 333333) + shifts
        rows = (x, x, y, y)
        verify(audit, future, labels, rows)
        with self.assertRaises(ValueError):
            verify(audit, future, labels, rows[::-1])
        for i in range(4):
            for k in range(10):
                bad = [list(row) for row in rows]
                bad[i][k] += 1
                with self.subTest(omit=i, field=k), self.assertRaises(ValueError):
                    verify(audit, future, labels, bad)

    def test_endpoint_order_and_context_positions(self):
        labels = ((0, 1, 0, 0), (1, 0, 0, 1))
        proposal = [0] * 48
        for slot in (1, 22, 24, 47):
            proposal[slot] = P
        # Gains are (+1, +1, -1, +1)/12. Omitting the third article
        # leaves exactly three identical gains. Other folds have SE 1/18.
        x = (27778, 0, 55556, 0, 666667, 0, 0, 0, 0, 0)
        y = (83333, 0, 0, 0, 1000000, 0, 0, 0, 0, 0)
        verify((ZERO, proposal, ZERO), FLAT, labels, (x, x, y, x))
        with self.assertRaises(ValueError):
            verify((ZERO, proposal, ZERO), FLAT, labels[::-1], (x, x, y, x))

    def test_cancellation_precedes_win_count(self):
        # Six wins and six losses on each individual article cancel.
        verify((ZERO, (P,) * 48, ZERO), FLAT, ((1,) * 4, (0,) * 4), EMPTY)

    def test_exact_half_even_and_negative_shift(self):
        # +0.5 and -1.5 millionths. The RMS values are 0.5 and 1.5.
        future = ((9,) * 48, (12,) * 48, ZERO)
        row = (0,) * 6 + (0, 2, 0, -2)
        verify(FLAT, future, LABELS, (row,) * 4)
        other = ((15,) * 48, ZERO, (36,) * 48)
        verify(FLAT, other, LABELS, ((0,) * 6 + (2, 4, -2, 4),) * 4)

    def test_input_checks(self):
        for invalid in (None, FLAT[:2], (ZERO[:-1], ZERO, ZERO),
                        ((True,) * 48, ZERO, ZERO), ((P+1,) * 48, ZERO, ZERO),
                        ((-1,) * 48, ZERO, ZERO)):
            with self.assertRaises(ValueError):
                verify(FLAT, invalid, LABELS, EMPTY)
            with self.assertRaises(ValueError):
                verify(invalid, FLAT, LABELS, EMPTY)
        for labels in (None, LABELS[:1], ((True,) * 4,) * 2, ((2,) * 4,) * 2):
            with self.assertRaises(ValueError):
                verify(FLAT, FLAT, labels, EMPTY)
        for folds in (None, EMPTY[:3], ((0,) * 9,) * 4, ((0.0,) * 10,) * 4):
            with self.assertRaises(ValueError):
                verify(FLAT, FLAT, LABELS, folds)


if __name__ == "__main__":
    unittest.main()
