"""Synthetic checks only. Predictions are integer multiples of 1/6000000."""

from itertools import product
import unittest

from check_choice import check


S = 6_000_000
M = 1_000_000
ZERO = (0,) * 48
ONE = (S,) * 48
HALF = (S // 2,) * 48
FALSE = ((0,) * 4,) * 2
TRUE = ((1,) * 4,) * 2


class Choice(unittest.TestCase):
    def test_paired_articles_and_terminal_isolation(self):
        audit = (ZERO, ONE, HALF)
        future = (HALF, ZERO, ONE)
        # Article gains are (-1, 1, 1, 1) and (-1/4, 3/4, 3/4, 3/4).
        features = (500000, 500000, 500000, 250000, 750000, 750000,
                    500000, 500000, -500000, 500000)
        for y in product((0, 1), repeat=8):
            target = (y[:4], y[4:])
            losses = (12*S*S, 6*sum(y)*S*S, 6*(8-sum(y))*S*S)
            self.assertIsNone(check(audit, future, ((0, 1, 1, 1),)*2, target,
                                    features, losses))

    def test_endpoint_major_and_identical_article_weights(self):
        p = ZERO[:24] + ONE[:24]
        q = ONE[:24] + ZERO[:24]
        labels = ((1, 1, 1, 1), (0, 0, 0, 0))
        features = (500000, -500000, 0, 0, M, 0, 707107, 707107, 500000, 500000)
        self.assertIsNone(check((ZERO, q, p), (ZERO, q, p), labels, labels, features,
                                (24*S*S, 0, 48*S*S)))
        # One of the twelve predictions on just the second article differs.
        single = ZERO[:29] + (S,) + ZERO[30:]
        features = (20833, 0, 20833, 0, 250000, 0, 144338, 0, 20833, 0)
        self.assertIsNone(check((ZERO, single, ZERO), (ZERO, single, ZERO), TRUE,
                                ((0, 0, 0, 0), (0, 1, 0, 0)), features,
                                (6*S*S, 5*S*S, 6*S*S)))

    def test_unrounded_wins_and_even_half_ties(self):
        # A one-tick change beats zero but rounds to zero gain. The shift
        # magnitudes are exactly 0.5 and 1.5 millionths, respectively.
        future = ((10,)*48, (13,)*48, (1,)*48)
        losses = (4800, 8112, 48)
        features = (0, 0, 0, 0, M, 0, 0, 2, 0, -2)
        self.assertIsNone(check((ZERO, (1,)*48, ZERO), future, TRUE, FALSE,
                                features, losses))
        with self.assertRaises(ValueError):
            check((ZERO, (1,)*48, ZERO), future, TRUE, FALSE,
                  features[:6] + (1, 2, 1, -2), losses)

    def test_corrupt_values_and_types(self):
        base = [(ZERO, ZERO, ZERO)] * 2 + [FALSE, FALSE, (0,)*10, (0,)*3]
        self.assertIsNone(check(*base))
        for pos, bad in enumerate((
            [base[0][:2], (ZERO, ZERO, (1,)*47), (ZERO, ZERO, (False,)*48)],
            [(ZERO, ONE, (-1,)*48), (ZERO, (S+1,)*48, HALF), list(base[1])],
            [((False,)*4, (0,)*4), FALSE[:1]],
            [((0,)*4, (2,)*4), ((0,)*4, (0,)*3)],
            [(1,)+(0,)*9, (0.0,)*10, (0,)*11],
            [(0, 0, 1), (0, False, 0), [0, 0, 0]],
        )):
            for value in bad:
                args = base.copy()
                args[pos] = value
                with self.subTest(position=pos), self.assertRaises(ValueError):
                    check(*args)


if __name__ == "__main__":
    unittest.main()
