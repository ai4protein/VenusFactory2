"""Exact rankings and fitting controls for anonymous word positions.

This module has no file access. Target shortlists can be derived without
providing target outcomes. Only the 30 designated fit articles set priors.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations_with_replacement

from decision_trace import Sheet, count, need, p

SIZE = 80
LIMIT = 16
DIM = len(p.FEATURE)
SQUARE = 1_000_000
PRODUCTS = tuple(combinations_with_replacement(range(DIM), 2))


@dataclass(frozen=True, slots=True)
class Document:
    vectors: tuple[tuple[int, ...], ...]

    def __post_init__(self):
        need(type(self.vectors) is tuple and len(self.vectors) == SIZE, "wrong number of positions")
        for v in self.vectors:
            need(type(v) is tuple and len(v) == DIM and all(count(z, 1000) for z in v),
                 "non-numerical feature")

    @classmethod
    def load(cls, rows):
        need(type(rows) is list and all(type(v) is list for v in rows))
        return cls(tuple(tuple(v) for v in rows))


def flags(values):
    need(type(values) in (list, tuple) and len(values) == SIZE and all(count(y, 1) for y in values))
    return sum(y << i for i, y in enumerate(values))


@dataclass(frozen=True, slots=True)
class Marked:
    document: Document
    mask: int

    def __post_init__(self):
        need(type(self.document) is Document and count(self.mask, (1 << SIZE) - 1))

    @classmethod
    def load(cls, rows, labels):
        return cls(Document.load(rows), flags(labels))


def raw_scores(rank, doc):
    need(type(doc) is Document)
    if type(rank) is Ridge:
        return tuple(rank.score(v) for v in doc.vectors)
    need(type(rank) is p.Polynomial and rank.field == "rank")
    program = tuple((w, p.FEATURE.index(f[0]), p.FEATURE.index(f[1]) if len(f) == 2 else DIM)
                    for w, f in rank.terms)
    return tuple(sum(w * v[x] * v[y] for w, x, y in program)
                 for row in doc.vectors for v in (row + (1000,),))


def best(scores, limit):
    need(0 < limit <= len(scores))
    # sorted is stable. Equal scores preserve the locked position order.
    return sum(1 << i for i in sorted(range(len(scores)), key=scores.__getitem__, reverse=True)[:limit])


def shortlist(rank, doc):
    return best(raw_scores(rank, doc), LIMIT)


def support(rank, checked, prior):
    need(type(checked) is Marked)
    values = raw_scores(rank, checked.document)
    picks = tuple(best(values[j:j + 8], 2) for j in range(0, SIZE, 8))
    hits = tuple((v & (checked.mask >> (8 * i))).bit_count() for i, v in enumerate(picks))
    return Sheet(prior, picks, hits)


def fit_set(articles):
    need(type(articles) is tuple and len(articles) == 30 and all(type(v) is Marked for v in articles),
         "only the 30 fitting documents")


def prior(rank, articles):
    fit_set(articles)
    total = sum((shortlist(rank, doc.document) & doc.mask).bit_count() for doc in articles)
    return p.scaled(total, LIMIT * len(articles))


def terms(v, quadratic):
    out = (SQUARE, *(s * 1000 for s in v))
    if quadratic:
        out += tuple(v[x] * v[y] for x, y in PRODUCTS)
    return out


@dataclass(frozen=True, slots=True)
class Ridge:
    quadratic: bool
    weights: tuple[int, ...]

    def __post_init__(self):
        need(type(self.quadratic) is bool and type(self.weights) is tuple)
        need(len(self.weights) == 1 + DIM + (len(PRODUCTS) if self.quadratic else 0))
        need(all(type(w) is int for w in self.weights))

    def score(self, v):
        return sum(w * x for w, x in zip(self.weights, terms(v, self.quadratic), strict=True))


def solve(rows):
    """Fraction-free elimination on a positive definite integer system."""
    size = len(rows)
    need(size > 0 and all(len(row) == size + 1 and all(type(x) is int for x in row)
                         for row in rows), "normal equations")
    values = [list(row) for row in rows]
    denominator = 1
    for i, row in enumerate(values):
        pivot = row[i]
        need(pivot > 0, "non-positive pivot")
        for other in values[i + 1:]:
            for j in range(i + 1, size + 1):
                raw = pivot * other[j] - row[j] * other[i]
                other[j], remainder = divmod(raw, denominator)
                need(remainder == 0, "non-integral elimination")
            other[i] = 0
        denominator = pivot
    result = [Fraction(0)] * size
    for i in reversed(range(size)):
        tail = sum(values[i][j] * result[j] for j in range(i + 1, size))
        result[i] = (Fraction(values[i][-1]) - tail) / values[i][i]
    need(all(sum(row[j] * result[j] for j in range(size)) == row[-1] for row in rows),
         "residual check failed")
    return tuple(result)


def fit(articles, quadratic):
    fit_set(articles)
    need(type(quadratic) is bool)
    width = 1 + DIM + int(quadratic) * len(PRODUCTS)
    data = [[0] * (width + 1) for _ in range(width)]
    for doc in articles:
        for j, row in enumerate(doc.document.vectors):
            x = terms(row, quadratic)
            y = (doc.mask >> j) & 1
            indices = [(k, value) for k, value in enumerate(x) if value]
            for k, val in indices:
                target = data[k]
                for r, other in indices:
                    target[r] += val * other
                target[-1] += val * y * SQUARE
    for j in range(1, width):
        data[j][j] += SQUARE ** 2
    return Ridge(quadratic, tuple(round(w * SQUARE) for w in solve(data)))
