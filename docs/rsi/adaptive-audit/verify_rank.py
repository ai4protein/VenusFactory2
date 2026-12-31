"""Independent regression normal equations, ranking comparisons and fit scores."""
from fractions import Fraction
from hashlib import sha256

import numpy as np

import rank_data as d
from rank_data import need


def exact_ridge(matrix, answer):
    """Uncentered sufficient statistics and fraction-free elimination."""
    q = np.asarray(matrix, dtype=np.int64).reshape(-1, 12, 12)
    n = len(q)
    need(1 <= n <= 288)
    x = q.reshape(-1, 12)
    by_q = q.sum(axis=1)
    picked = q[np.arange(n), answer.ravel()].sum(axis=0)
    gram = 12 * (x.T@x) - by_q.T@by_q
    gram += (12*10**12*n//10) * np.eye(12, dtype=np.int64)
    vector = (12*picked - x.sum(axis=0))*10**6
    full = np.column_stack((gram, vector)).tolist()
    last = 1
    for k in range(11):
        pivot = full[k][k]
        need(pivot > 0)
        for i in range(k+1, 12):
            for j in range(k+1, 13):
                z = full[i][j]*pivot - full[i][k]*full[k][j]
                full[i][j], rem = divmod(z, last)
                need(rem == 0)
            full[i][k] = 0
        last = pivot
    values = [None]*12
    for i in reversed(range(12)):
        z = full[i][12] - sum(full[i][k]*values[k] for k in range(i+1, 12))
        values[i] = Fraction(z)/full[i][i]
    largest = max(map(abs, values))
    need(largest > 0)
    weights = [round(w*900/largest) for w in values]
    return tuple((v, chr(i+97)) for i, v in enumerate(weights) if v)


def ordered(poly, matrix):
    """Rank by counting pairwise wins over a candidate, without sorting."""
    score = np.zeros(matrix.shape[:-1], dtype=np.int64)
    for weight, symbols in poly.terms:
        term = weight
        for letter in symbols:
            term = matrix[..., ord(letter)-97] * term
        score += term * 10**(6*(2-len(symbols)))
    rank = np.ones(score.shape, dtype=np.int64)
    for i in range(12):
        # Earlier equal scores outrank a later candidate.
        rank[..., i] += np.sum(score[..., :i] >= score[..., i, None], axis=-1)
        rank[..., i] += np.sum(score[..., i+1:] > score[..., i, None], axis=-1)
    return rank


def utilities(ranks, labels):
    j, k = np.indices(labels.shape)
    chosen = ranks[j, k, labels]
    return np.sum(27720 // chosen, axis=1)


def priors(roots, ref, fit):
    matrix, answer = d.split(fit, "held")
    need(ref.fixed[-1].terms == exact_ridge(matrix, answer))
    held = d.Endpoint(fit)
    for rule in roots:
        tested = ordered(rule, matrix)
        need(np.array_equal(tested, d.ranking(rule, matrix)))
        score = utilities(tested, answer)
        need(np.array_equal(held.values(rule), score))
        denom = 27720*answer.size
        mean = (1000*int(score.sum()) + denom//2)//denom
        need(mean == ref.prior(rule))


def policies(arms, ref):
    roots = set(ref.fixed)
    for seq in arms.values():
        roots.update(q.rank for q in seq if q is not None)
    return sorted(roots, key=lambda obj: obj.terms)


def verify(roots, x, y, ranker=None, held=None):
    need((ranker is None) != (held is None))
    trail = sha256()
    for rule in roots:
        ranks = ordered(rule, x)
        trial = ranker(rule) if ranker else d.ranking(rule, x)
        need(np.array_equal(trial, ranks))
        trail.update(ranks.astype(np.uint8).tobytes())
        if held is not None:
            values = utilities(ranks, y)
            need(np.array_equal(values, held.values(rule)))
            trail.update(values.astype("<i8").tobytes())
    return dict(functions=len(roots), questions=y.size, comparisons=len(roots)*y.size,
                trace=trail.hexdigest())


def support(arms, ref, training, data, bank):
    methods = policies(arms, ref)
    priors(methods, ref, training)
    return {name: verify(methods, *d.split(data, name), ranker=lookup)
            for name, lookup in (("audit", bank.audit), ("delay", bank.delayed))}


def terminal(arms, ref, data, held):
    methods = policies(arms, ref)
    return verify(methods, *d.split(data, "held"), held=held)
