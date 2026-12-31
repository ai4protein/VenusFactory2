"""Rank construction on numerical similarities. No titles or study identifiers."""
from fractions import Fraction as Q
from functools import lru_cache
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parent
MODULE = ROOT.parents[2] / "src/agent/scientist/evidence_lab"
sys.path.insert(0, str(MODULE))
sys.path.insert(0, str(ROOT.parent / "citation-feedback"))
import audit_policy as p  # noqa: E402
from transport import digest, need, pack  # noqa: E402

SCALE = 1_000_000
FIXED = ("blend", "bm25", "character", "cosine", "stem", "ridge")
CODES = ("35b 25d 20g 10i 10k", "1b", "1g", "1d", "1i")


def split(rows, kind):
    examples = [r[kind] for r in rows]
    n = len(examples)
    k = len(examples[0])
    need(kind in ("audit", "delay", "held") and k in (5, 7, 12))
    x = np.array([[v[1] for v in row] for row in examples], dtype=np.int64)
    y = np.array([[v[0] for v in row] for row in examples], dtype=np.int64)
    need(x.shape == (n, k, 12, 12) and y.shape == (n, k))
    need(x.min() >= 0 and x.max() <= SCALE and y.min() >= 0 and y.max() <= 11)
    need(np.isin(x.max(axis=-2), (0, SCALE)).all())
    x.flags.writeable = y.flags.writeable = False
    return x, y


def solve(a, b):
    """Rational elimination with no pivot ambiguity for positive definite inputs."""
    n = len(b)
    table = [list(map(Q, row))+[Q(z)] for row, z in zip(a, b, strict=True)]
    for i in range(n):
        divisor = table[i][i]
        need(divisor > 0)
        table[i] = [v/divisor for v in table[i]]
        for j in range(n):
            if j != i:
                t = table[j][i]
                table[j] = [x-t*y for x, y in zip(table[j], table[i], strict=True)]
    return [r[-1] for r in table]


def ridge(x, y):
    """Center within questions and penalize the squared coefficient norm by 0.1 per query."""
    n = y.size
    need(0 < n <= 288 and x.shape == (*y.shape, 12, 12))
    z = 12*x - x.sum(axis=-2, keepdims=True)
    z = z.reshape(-1, 12)
    target = (12*(np.arange(12) == y[..., None]).astype(np.int64)-1).reshape(-1)
    gram = z.T @ z + np.eye(12, dtype=np.int64)*(144*SCALE*SCALE*n//10)
    rhs = SCALE*(z.T @ target)
    coeff = solve(gram.tolist(), rhs.tolist())
    amplitude = max(map(abs, coeff))
    need(amplitude > 0)
    weights = [round(900*v/amplitude) for v in coeff]
    terms = tuple((w, k) for k, w in zip(p.FEATURE, weights, strict=True) if w)
    return p.Polynomial("rank", terms)


def ranking(poly, x):
    """Strict ranks from largest score to smallest with stable shuffled-order ties."""
    need(poly.field == "rank" and x.dtype == np.int64 and x.shape[-2:] == (12, 12))
    v = {name: x[..., col] for col, name in enumerate(p.FEATURE)}
    scores = poly.score(v, SCALE)
    need(scores.dtype == np.int64)
    top = np.argsort(-scores, axis=-1, kind="stable")
    order = (np.argsort(top, axis=-1)+1).astype(np.uint8)
    order.flags.writeable = False
    return order


def total(order, answer):
    need(order.shape[:-1] == answer.shape)
    ranks = np.take_along_axis(order, answer[..., None], axis=-1)[..., 0]
    return np.take(np.array(p.RECIPROCAL, dtype=np.int64), ranks).sum(axis=-1)


def point_fit(poly, x, y):
    aggregate = int(total(ranking(poly, x), y).sum())
    return p.scaled(aggregate, p.DEN*y.size)


class Reference:
    """Only the final panel of the dedicated fitting journals informs these priors."""

    def __init__(self, rows):
        x, y = split(rows, "held")
        need(1 <= len(x) <= 24 and y.shape[1] == 12)
        self.prior = lru_cache(maxsize=512)(lambda poly: point_fit(poly, x, y))
        base = tuple(p.Polynomial.parse("rank", s) for s in CODES)
        self.fixed = (*base, ridge(x, y))
        need(self.fixed[0] == p.INITIAL.rank and len(set(self.fixed)) == 6)

    def export(self):
        return {s: dict(rank=r.encode(), mean=self.prior(r))
                for s, r in zip(FIXED, self.fixed, strict=True)}


class Support:
    """The policy sees rank orders and the two responses requested in a turn."""

    def __init__(self, rows):
        self.n = len(rows)
        need(self.n > 1 and all("audit" in r and "delay" in r for r in rows))
        x, self._answer = split(rows, "audit")
        d, self._delay = split(rows, "delay")
        need(self._delay.shape == (self.n, 5) and self._answer.shape[1] in (7, 12))
        self.pool = self._answer.shape[1]
        self.audit = lru_cache(maxsize=256)(lambda poly: ranking(poly, x))
        self.delayed = lru_cache(maxsize=256)(lambda poly: ranking(poly, d))

    def immediate(self, item, index):
        return self._answer[item, index]

    def response(self, item, turn):
        return self._delay[item, turn-1]


class Endpoint:
    """Loaded in the feedback or scoring process. Never passed to a controller."""

    def __init__(self, rows):
        self.n = len(rows)
        x, y = split(rows, "held")
        need(y.shape == (self.n, 12))
        self.values = lru_cache(maxsize=256)(lambda poly: total(ranking(poly, x), y))


def fixed_order(namespace, j):
    need(namespace in ("wave1", "wave2", "wave3", "wave4", "evaluate"))
    need(type(j) is int and 0 <= j < 384)
    return tuple(sorted(range(6), key=lambda i: digest(pack(["fixed-choice-v1", namespace, j, i]))))
