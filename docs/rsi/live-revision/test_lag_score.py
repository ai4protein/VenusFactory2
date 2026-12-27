"""Synthetic row-wise oracles for lag_score's aggregated window calculations."""
from copy import deepcopy
from fractions import Fraction as Q
import json
from random import Random
import unittest

from lag_score import aggregate, ceiling, controls, loss, offers


S = 1_000_000
NAMES = ("q", "journal", "weekday", "recent", "combined", "selector", "eb", "mixture")


def direct(batch, mask):
    total = Q()
    for p, y in batch:
        parts = [p[j+1] if mask & (1 << j) else p[0] for j in range(4)]
        probability = Q(sum(parts), 4*S)
        total += (probability-y)**2
    return 10_000*total/len(batch)


def comparator(batch, j):
    return 10_000*sum((Q(p[j], S)-y)**2 for p, y in batch)/len(batch)


def synthetic(rng, n):
    return tuple((tuple(rng.randint(0, S) for _ in range(7)), rng.randrange(2))
                 for _ in range(n))


class ScoringTests(unittest.TestCase):
    def test_named_controls_and_full_weight_signals(self):
        stats = aggregate((((500000, 0, S, 250000, 750000, 0, S), 0),))
        result = controls(stats)
        self.assertEqual(tuple(result), NAMES)
        self.assertEqual(tuple(result.values()), (2500, 0, 10000, 625, 5625, 0, 10000, 2500))
        self.assertTrue(all(type(value) is Q for value in result.values()))
        self.assertEqual(offers(stats), (2500, -7500, 1875, -3125))
        self.assertTrue(all(type(v) is Q for v in offers(stats)))
        self.assertEqual(loss(stats, 1), Q(5625, 4))
        self.assertNotEqual(result["q"]-loss(stats, 1), offers(stats)[0])
        self.assertEqual(loss(stats, 0), result["q"])
        self.assertEqual(loss(stats, 15), result["mixture"])

    def test_no_rounding_after_mixing_and_large_integer_sums(self):
        one = aggregate((((0, 1, 0, 0, 0, 0, 0), 0),))
        self.assertEqual(loss(one, 1), Q(1, 1_600_000_000))
        self.assertEqual(offers(one)[0], -Q(1, 100_000_000))
        repeated = aggregate((((S-1,)*7, 0),)*10001)
        self.assertGreater(repeated["errors"][0], 2**53)
        self.assertEqual(loss(repeated, 15), Q((S-1)**2, 10**8))
        self.assertEqual(ceiling(repeated, repeated), Q())

    def test_joint_prediction_dependence(self):
        # Equal individual Brier scores can yield unequal mixture losses.
        together = aggregate((((0, S, S, 0, 0, 0, 0), 0), ((0,)*7, 0)))
        apart = aggregate((((0, S, 0, 0, 0, 0, 0), 0), ((0, 0, S, 0, 0, 0, 0), 0)))
        self.assertEqual(offers(together), offers(apart))
        self.assertEqual(loss(together, 3), 1250)
        self.assertEqual(loss(apart, 3), 625)

    def test_legal_trial_first_and_equal_windows(self):
        p = (0, S, 0, 0, 0, 0, 0)
        bad = aggregate(((p, 0),)*9)
        good = aggregate(((p, 1),))
        # Retaining after a costly trial earns (-625+4375)/2. A free
        # continuation without entry would give an unattainable 4375/2.
        self.assertEqual(ceiling(bad, good), 1875)
        self.assertEqual(ceiling(good, bad), Q(4375, 2))
        self.assertEqual(ceiling(bad, bad), 0)
        self.assertIs(type(ceiling(good, good)), Q)

    def test_rowwise_all_masks_controls_and_81_actions(self):
        rng = Random(204)
        legal = [(b, c) for b in range(16) for c in range(16) if c & ~b == 0]
        self.assertEqual(len(legal), 81)
        for n in range(1, 12):
            b, c = synthetic(rng, n), synthetic(rng, 13-n)
            tables = []
            for rows in (b, c):
                original = aggregate(rows)
                stats = json.loads(json.dumps(original, allow_nan=False))
                self.assertEqual(set(stats), {"n", "errors", "distances"})
                self.assertEqual((stats["n"], len(stats["errors"]), len(stats["distances"])),
                                 (len(rows), 7, 10))
                self.assertEqual(stats, aggregate(rows[::-1]))
                self.assertEqual(stats, aggregate(tuple((tuple(S-v for v in p), 1-y)
                                                        for p, y in rows)))
                scores = [direct(rows, mask) for mask in range(16)]
                self.assertEqual([loss(stats, mask) for mask in range(16)], scores)
                fixed = [comparator(rows, j) for j in range(7)]
                self.assertEqual(list(controls(stats).values()), fixed+[scores[15]])
                self.assertEqual(offers(stats), tuple(fixed[0]-v for v in fixed[1:5]))
                self.assertEqual(stats, original)
                tables.append(scores)
            trial, audit = tables
            optimum = max((trial[0]-trial[i]+audit[0]-audit[j])/2 for i, j in legal)
            self.assertEqual(ceiling(aggregate(b), aggregate(c)), optimum)

    def test_malformed_batches(self):
        p = (0,)*7
        for batch in ((), [], [(p, 0)], ((p,),), ((p, 2),), ((p, True),), ((p, 0.0),),
                      ((p[:6], 0),), ((p+(0,), 0),), ((list(p), 0),)):
            with self.subTest(batch=batch), self.assertRaises(ValueError):
                aggregate(batch)
        for value in (-1, S+1, 0.0, False, None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                aggregate((((value, *p[1:]), 1),))

    def test_bad_masks_and_inconsistent_aggregates(self):
        stats = aggregate((((0,)*7, 0),))
        for mask in (-1, 16, True, 1.0, None):
            with self.subTest(mask=mask), self.assertRaises(ValueError):
                loss(stats, mask)
        for bad in (dict(stats, n=False), dict(stats, n=0), dict(stats, errors=[0]*6),
                    dict(stats, distances=[False]*10), dict(stats, rows=[]), dict(stats, errors=[1]*7,
                    distances=[1]*10), dict(stats, errors=[2, 0, 0, 0, 0, 0, 0])):
            with self.subTest(kind=list(bad)), self.assertRaises(ValueError):
                ceiling(stats, bad)
        bad = deepcopy(stats)
        bad["distances"][0] = S**2+1
        with self.assertRaises(ValueError):
            controls(bad)
        with self.assertRaises(ValueError):
            offers(bad)


if __name__ == "__main__":
    unittest.main()
