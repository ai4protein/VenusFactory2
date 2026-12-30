"""Tests using only simulated title similarities and comparison vectors."""

from collections import Counter
from copy import deepcopy
from fractions import Fraction as Q
from itertools import permutations
from random import Random
from unittest import TestCase

from retrieval import SCORES, fit, forecasts, fused, outcomes, quality
from trial import (
    INITIAL,
    PRIMARY,
    UNSEEN,
    UNIT,
    chosen,
    cycle,
    mean,
    observe,
    offers,
    predict,
    prepare,
    trials,
    values as group_scores,
)


def article(j):
    return [
        [[UNIT * int((i + j + c) % 12 == k) for c in range(12)] for k in range(12)] for i in range(8)
    ]


def invented(size=11):
    rng = Random(7198)
    return {
        j: tuple(
            tuple(tuple(rng.randrange(UNIT + 1) for _ in range(4)) for m in range(8)) for b in range(4)
        )
        for j in range(size)
    }


class Rank(TestCase):
    def test_exact_tie_average(self):
        for values, i in (((2, 3, 1, 2, 2, 3, 2, 0), 0), ((2, 2, 2, 2), 2), ((3, 2, 1, 0), 2)):
            ties = [j for j, x in enumerate(values) if x == values[i]]
            ranks = [sum(x > values[i] for x in values) + p.index(i) + 1 for p in permutations(ties)]
            expected = []
            for scores in (
                [Q(1, k) for k in ranks],
                [k == 1 for k in ranks],
                [k <= 5 for k in ranks],
                [Q(len(values) - k, len(values) - 1) for k in ranks],
            ):
                expected.append(round(Q(sum(scores), len(scores)) * UNIT))
            self.assertEqual(tuple(expected), quality(values, i))
            self.assertEqual(
                fused(values)[i], round(10**12 * sum(Q(1, 60 + k) for k in ranks) / len(ranks))
            )

    def test_fit_and_independence(self):
        features = {j: [article(j), article(j)] for j in range(2)}
        keys = {j: (tuple(range(8)), tuple(range(8))) for j in features}
        beta = fit(features, keys, [0], 4)
        self.assertGreater(beta[0], 0)
        self.assertEqual(len(set(beta[1:])), 1)
        self.assertLess(beta[-1], 0)
        first = forecasts(features[0][0][0], beta)[7]
        self.assertGreater(first[0], first[1])
        keys[1] = (tuple(reversed(range(8))), tuple(range(4)))
        self.assertEqual(fit(features, keys, [0], 4), beta)
        before = outcomes(features, keys, beta)
        self.assertEqual(set(before), set(SCORES))
        self.assertEqual(before["mrr"][0][-1][-1], (UNIT,) * 4)
        self.assertEqual(before["reverse"][0][-1][-1], (UNIT,) * 4)
        self.assertEqual(len(before["mrr"][1]), 3)
        for i in range(4, 8):
            features[1][1][i] = None
        self.assertEqual(before, outcomes(features, keys, beta))

    def test_relabel_candidates(self):
        features = {5: [article(0), article(4)]}
        keys = {5: (tuple(range(8)), tuple(range(8)))}
        beta = (50000,) * 12
        before = outcomes(features, keys, beta)
        for art in features[5]:
            for matrix in art:
                matrix.reverse()
        keys[5] = (tuple(range(11, 3, -1)),) * 2
        self.assertEqual(before, outcomes(features, keys, beta))


class Choices(TestCase):
    def test_balance_and_disjointness(self):
        self.assertEqual(len(set(map(frozenset, PRIMARY + UNSEEN))), 48)
        for s in (PRIMARY, UNSEEN):
            self.assertEqual(len(s), 24)
            for v in zip(*s, strict=True):
                self.assertEqual(Counter(v), {k: 3 for k in range(8)})
            self.assertEqual(
                {(a, b) for p, q, r in s for a, b in ((q, p), (p, r), (q, r))},
                {(i, j) for i in range(8) for j in range(8) if i != j},
            )

    def test_own_predecessor(self):
        fixed = tuple((i,) * 4 for i in range(8))
        qs = offers(1, fixed, fixed)
        self.assertEqual(qs[0].methods, (1, 2, 0))
        self.assertTrue(all(q.methods[0] > q.methods[2] for q in qs if len(q.methods) == 3))
        self.assertTrue(
            all(q.audit == q.origin and q.view(2)[1] < 0 for q in qs if len(q.methods) == 3)
        )
        self.assertTrue(all(len(q.methods) == 2 for q in offers(1, ((3,) * 4,) * 8, fixed)))
        self.assertEqual(mean((0, 0, 1, 1)), 0)
        self.assertEqual(mean((0, 2, 1, 3)), 2)

    def test_no_terminal_evidence(self):
        X = invented()
        ids = [8, 9, 10]
        batches = [[0, 1], [2, 3], [4, 5], [6, 7]]
        view = observe(X, ids)
        Y = deepcopy(X)
        for j in ids:
            Y[j] = (*Y[j][:3], None)
        self.assertEqual(view, observe(Y, ids))
        lessons = prepare(X, batches)
        self.assertEqual(lessons, prepare(Y, batches))
        state = lessons.adapt(INITIAL, "aligned")
        self.assertNotEqual(state, lessons.adapt(INITIAL, "rotated"))
        self.assertEqual(lessons.adapt(INITIAL, "empty").units, frozenset())
        for s in ("separate", "other", "recent", "reused"):
            probes = trials(view, s)
            self.assertEqual(probes, trials(observe(Y, ids), s))
            out = predict(state, probes)
            for j in ids:
                self.assertEqual(len(out[j]), 24)
                self.assertEqual(len(chosen(probes[j], out[j])), 24)
                table = group_scores(probes[j], out[j], X[j][2])
                self.assertEqual(len(table), 4)
                self.assertTrue(all(len(v) == 4 for v in table))
        with self.assertRaises(ValueError):
            trials({j: X[j] for j in ids})
        with self.assertRaises(ValueError):
            prepare(X, batches[:3] + [[4, 7]])

    def test_rotations(self):
        data = invented()
        ids = [2, 4, 5]
        batch = prepare(data, [ids, [0, 1], [6, 7], [8, 9]]).batches[0]
        qs, first, second = batch
        donors = cycle(ids)
        for q, a, b in zip(qs, first, second, strict=True):
            for k, m in enumerate(q.methods):
                self.assertEqual(a[k], mean(data[q.unit][3][m]))
                self.assertEqual(b[k], mean(data[donors[q.unit]][3][m]))
        self.assertEqual(set(donors), set(donors.values()))
        self.assertTrue(all(i != v for i, v in donors.items()))
