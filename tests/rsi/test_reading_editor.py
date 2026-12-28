"""Synthetic checks for feedback assignment and rank editing."""
from itertools import combinations
from random import Random
import unittest

from agent.scientist.evidence_lab.reading_editor import (
    Decision, Feedback, Pool, Rule, blend, correct, summarize,
)


class ReadingTests(unittest.TestCase):
    def setUp(self):
        self.matrix = tuple((x, 7-x)*3 for x in range(8))
        self.pool = Pool(self.matrix)
        self.p = Rule((120, 0, 0, 0, 0, 0))
        self.q = Rule((0, 120, 0, 0, 0, 0))
        self.item = self.p.commit(self.pool)

    def test_only_ranks_reach_decision(self):
        self.assertEqual(self.item.selected, (7, 6))
        self.assertEqual(Rule((20,)*6).choose(self.pool), (0, 1))
        with self.assertRaises(ValueError):
            Decision(self.p, self.pool, (6, 7))
        with self.assertRaises(ValueError):
            Decision(self.p, self.pool, (0, 1))
        with self.assertRaises(ValueError):
            Pool(tuple(row+(1,) for row in self.matrix))

    def test_bad_columns_and_labels(self):
        for ranks in (self.matrix[1:], self.matrix[:-1]+(self.matrix[0],),
                      ((True,)*6,)+self.matrix[1:], list(self.matrix)):
            with self.assertRaises(ValueError):
                Pool(ranks)
        for x in (True, 2, None, 0.0):
            with self.assertRaises(ValueError):
                self.item.reveal((x,)+(1,)*7)
        for w in ((120,), (True, 119, 0, 0, 0, 0), (121, -1, 0, 0, 0, 0), (19,)*6):
            with self.assertRaises(ValueError):
                Rule(w)

    def test_empty_or_wrong_parent(self):
        with self.assertRaises(ValueError):
            summarize(self.p, [])
        with self.assertRaises(ValueError):
            summarize(self.q, [self.item.reveal((1,)*8)])

    def test_signed_contrasts(self):
        # Lost positive at 0 vs rejected mean 2.5. Admitted negative at 7
        # vs selected mean 6.5. Other columns reverse direction.
        one = self.item.reveal((1, 0, 0, 0, 0, 0, 1, 0))
        signal = summarize(self.p, [one])
        self.assertEqual(signal, Feedback(1, 1, (-150, 150)*3, (30, -30)*3))
        self.assertEqual(correct(self.p, signal).weights, (60, 20, 0, 20, 0, 20))
        self.assertEqual(one.yield_count(), 1)

    def test_no_possible_swap(self):
        for labels in ((1,)*8, (0,)*8, (0,)*7+(1,), (0, 1)*3+(1, 1)):
            state = summarize(self.p, [self.item.reveal(labels)])
            self.assertEqual(state.correctable, 0)
            self.assertEqual(correct(self.p, state), self.p)

    def test_centering_for_each_parent(self):
        for parent in (self.p, self.q, Rule((20,)*6)):
            decision = parent.commit(self.pool)
            for positives in range(1, 7):
                arrangements = []
                out = sorted(set(range(8))-set(decision.selected))
                for picked in decision.selected:
                    for missed in combinations(out, positives):
                        labels = tuple(int(i in missed or i == picked) for i in range(8))
                        arrangements.append(decision.reveal(labels))
                state = summarize(parent, arrangements)
                self.assertEqual(state.correctable, len(arrangements))
                self.assertEqual(state.contrast(), (0,)*6)

    def test_permutation_preserves_yield_but_can_change_signal(self):
        item = self.item.reveal((1, 0, 0, 0, 0, 0, 1, 0))
        seen = set()
        for seed in range(32):
            other = item.shuffle(Random(seed))
            self.assertEqual(sum(other.labels), sum(item.labels))
            self.assertEqual(item.yield_count(), other.yield_count())
            self.assertEqual(other.decision, self.item)
            seen.add(summarize(self.p, [other]))
        self.assertGreater(len(seen), 1)

    def test_quotas(self):
        self.assertEqual(blend(self.p, (-1,)*6, 60), self.p)
        self.assertEqual(blend(self.p, (1,)*6, 1).weights, (120, 0, 0, 0, 0, 0))
        self.assertEqual(blend(self.p, (1,)*6, 120).weights, (20,)*6)
        for x in (-1, True, 121):
            with self.assertRaises(ValueError):
                blend(self.p, (1,)*6, x)
