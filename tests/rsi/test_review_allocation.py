"""Synthetic tests for the paired review score and exact quota allocator."""

from itertools import permutations, product
from random import Random
import unittest

from agent.scientist.evidence_lab.program_judge import FIELDS, Selector
from agent.scientist.evidence_lab.review_allocation import assign, free, scores


ZERO = (0,) * 10
AUDIT = Selector(dict(install="a", restore="r"))
SHRUNK = Selector(dict(install=["sub", "a", "s"], restore=["sub", "r", "t"]))


def oracle(rows):
    """Enumerate every action vector, grouped by its exact action counts."""
    groups = {}
    for path in product(range(3), repeat=len(rows)):
        counts = tuple(path.count(a) for a in range(3))
        total = sum(row[a] for row, a in zip(rows, path, strict=True))
        candidate = -total, path
        if counts not in groups or candidate < groups[counts]:
            groups[counts] = candidate
    return {key: path for key, (_, path) in groups.items()}


class ReviewScores(unittest.TestCase):
    def test_fixed_controls_and_all_features(self):
        x = (25, 19, 15, 4, *ZERO[4:])
        self.assertEqual(scores(AUDIT, x), (0, 25, 19))
        self.assertEqual(scores(SHRUNK, x), (0, 10, 15))
        fields = tuple(range(-5, 5))
        for i, name in enumerate(FIELDS):
            rule = Selector(dict(install=name, restore=["sub", 0, name]))
            self.assertEqual(scores(rule, fields), (0, fields[i], -fields[i]))

    def test_clipping_and_exact_rounding(self):
        rule = Selector(dict(install=["div", "a", 2], restore=["div", "r", 2]))
        for x, y in ((1, 0), (3, 2), (5, 2), (7, 4)):
            self.assertEqual(scores(rule, (x, -x, *ZERO[2:])), (0, y, -y))
        clipped = Selector(dict(install=8, restore=-8))
        self.assertEqual(scores(clipped, ZERO), (0, 1_000_000, -1_000_000))
        guards = Selector(dict(install=["sub", ["mul", 8, 8], ["mul", 4, 8]],
                               restore=["div", 1, ["div", .000001, 2]]))
        self.assertEqual(scores(guards, ZERO), (0, 0, 0))

    def test_free_matches_locked_selector(self):
        rng = Random(186)
        mixed = Selector(dict(install=["ifpos", "d", ["mul", "w", "x"], ["div", "a", "s"]],
                              restore=["min", ["abs", "y"], ["max", "v", "e"]]))
        rows = [ZERO, (1,) * 10, (-1_000_000,) * 10, (1_000_000,) * 10]
        rows.extend(tuple(rng.randint(-1_000_000, 1_000_000) for _ in FIELDS) for _ in range(80))
        for rule in (AUDIT, SHRUNK, mixed):
            for row in rows:
                values = scores(rule, row)
                self.assertTrue(all(type(v) is int and abs(v) <= 1_000_000 for v in values))
                self.assertEqual(free(values), rule.choose(row))

    def test_invalid_selector_and_features(self):
        for bad in (None, AUDIT.export(), False, object()):
            with self.assertRaises(ValueError):
                scores(bad, ZERO)
        for bad in (None, list(ZERO), ZERO[1:], ZERO + (1,), (False, *ZERO[1:]),
                    (0.0,) * 10, (1_000_001,) * 10, (-1_000_001,) * 10):
            with self.assertRaises(ValueError):
                scores(AUDIT, bad)


class ReviewAllocation(unittest.TestCase):
    def assert_optimal(self, rows):
        for quotas, path in oracle(rows).items():
            self.assertEqual(assign(rows, quotas), path)

    def test_exhaustive_small_matrices_all_quotas(self):
        triples = tuple(product((-1, 0), repeat=3))
        for n in (1, 2, 3):
            for rows in product(triples, repeat=n):
                self.assert_optimal(rows)

    def test_permutations_and_tied_totals(self):
        rows = ((3, 8, -5), (5, 10, -5), (1, 2, 4), (0, 0, 3))
        for ordered in permutations(rows):
            self.assert_optimal(ordered)
        self.assertEqual(assign(rows[:2], (1, 1, 0)), (0, 1))

    def test_greedy_conflict_and_exact_negative_rewards(self):
        rows = [(0, 10, 9), (0, 8, -9)]
        self.assertEqual(assign(rows, (0, 1, 1)), (2, 1))
        self.assertEqual(assign(rows, (0, 0, 2)), (2, 2))
        self.assertEqual(assign([(0, -10, -9)], (0, 1, 0)), (1,))
        self.assertEqual(rows, [(0, 10, 9), (0, 8, -9)])

    def test_large_exact_oracle_and_offsets(self):
        huge = 10**500
        rows = [(huge, huge + 1, -huge), (huge, huge, -huge)]
        self.assertEqual(assign(rows, (1, 1, 0)), (1, 0))
        self.assertEqual(free(rows[0]), 1)
        self.assert_optimal(rows + [(-huge, -huge + 1, -huge - 1)])
        # With fixed counts, a constant offset per action cannot change placement.
        shifted = [tuple(v + step for v, step in zip(row, (8, 99, -100))) for row in rows]
        self.assertEqual(assign(shifted, (1, 1, 0)), (1, 0))

    def test_tie_priority_and_maximum_size(self):
        self.assertEqual(free((-2, -2, -2)), 0)
        self.assertEqual(free((0, 5, 5)), 1)
        self.assertEqual(free((-1, -2, 0)), 2)
        rows = [(10, -8, 1)] * 27
        self.assertEqual(assign(rows, (9, 9, 9)), (0,) * 9 + (1,) * 9 + (2,) * 9)
        self.assertEqual(assign(rows, (0, 0, 27)), (2,) * 27)

    def test_free_action_counts_reproduce_the_unconstrained_solution(self):
        rng = Random(180)
        for size in (1, 7, 9, 18, 27):
            rows = [tuple(rng.randrange(-3, 4) for _ in range(3)) for _ in range(size)]
            direct = tuple(map(free, rows))
            quotas = tuple(direct.count(i) for i in range(3))
            self.assertEqual(assign(rows, quotas), direct)

    def test_invalid_inputs(self):
        row = (0, 1, 0)
        for bad in (None, 0, [], [0, 1, 0], row[:2], row + (1,), (False, 1, 0),
                    (0, True, 0), (0, 1.0, 0), (0, "1", 0)):
            with self.assertRaises(ValueError):
                free(bad)
            with self.assertRaises(ValueError):
                assign([bad], row)
            with self.assertRaises(ValueError):
                assign([row], bad)
        for bad in ((0, 0, 0), (1, 1, 1), (-1, 1, 1), (2, -1, 0)):
            with self.assertRaises(ValueError):
                assign([row], bad)
        for bad in (None, [], (), {}, "x", iter([row])):
            with self.assertRaises(ValueError):
                assign(bad, (0, 0, 0))
        with self.assertRaises(ValueError):
            assign([row] * 28, (10, 9, 9))


if __name__ == "__main__":
    unittest.main()
