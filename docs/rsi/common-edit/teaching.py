"""Common training material for both edits. No article text or assessment labels."""
from dataclasses import replace
from fractions import Fraction
from itertools import permutations, combinations

from abstract_metadata import order
from journal_groups import TRAIN
from literature_http import need
from decision_trace import p
import shortlists as lists
from wave_summary import Example, base_summary

SIMPLE = ("1i", "2a -1l", "3i 1a -1l")
BLOCKS = tuple(range(12))
ORDERS = tuple(sorted(permutations(range(5)), key=lambda v: order("proposal_order", v))[:12])
TERMS = (*p.FEATURE, *(p.FEATURE[i] + p.FEATURE[j] for i, j in lists.PRODUCTS))


def lessons(groups, vectors, marks):
    """Return only the 15 fitting and two 24-pair teaching sets."""
    needed = {str(k) for k, r in enumerate(groups) if r[0] in TRAIN}
    need(needed == set(vectors) == set(marks))
    result = {k: [] for k in TRAIN}
    for k in sorted(needed, key=int):
        role, venue, omit = groups[int(k)]
        need(omit is False and type(venue) is int)
        need(set(marks[k]) == set(vectors[k]) == {"support", "target"})
        articles = [lists.Marked.load(vectors[k][tag], marks[k][tag]) for tag in ("support", "target")]
        result[role].append((venue, Example(*articles)))
    need({k: len(v) for k, v in result.items()} == TRAIN)
    return {k: tuple(v) for k, v in result.items()}


def compact(control):
    need(type(control) is lists.Ridge)
    coeff = control.weights[1:]
    scale = max(map(abs, coeff))
    if scale == 0:
        return None
    kept = sorted(range(len(coeff)), key=lambda j: (-abs(coeff[j]), j))[:16]
    terms = [(round(Fraction(999 * coeff[k], scale)), TERMS[k]) for k in kept]
    return p.Polynomial.parse("rank", " ".join(str(w) + key for w, key in terms if w))


def common(ranks):
    need(len(ranks) == 5 and all(type(poly) is p.Polynomial and poly.field == "rank" for poly in ranks))
    return tuple(replace(p.INITIAL, rank=rank) for rank in ranks)


def offers(programs, block, edits=()):
    need(type(block) is int and block in BLOCKS and type(edits) is tuple and len(edits) <= 2)
    need(len(programs) == 5 and all(type(r) is p.Rule for r in programs))
    menu = [p.INITIAL, *(programs[k] for k in ORDERS[block])]
    for turn, submission in zip((2, 4), edits):
        need(submission is None or type(submission) is p.Rule)
        menu[turn] = submission
    return tuple(menu)


def fit_articles(pairs):
    need(type(pairs) is tuple and len(pairs) == TRAIN["fit"])
    docs = tuple(a for v, row in pairs for a in (row.support, row.target))
    lists.fit_set(docs)
    return docs


def differences(ranks, docs):
    lists.fit_set(docs)
    active = [[lists.shortlist(poly, doc.document) for doc in docs] for poly in ranks]
    return [[i, j, sum(a != b for a, b in zip(active[i], active[j], strict=True))]
            for i, j in combinations(range(len(active)), 2)]


def baseline(lessons):
    docs = fit_articles(lessons["fit"])
    controls = tuple(lists.fit(docs, flag) for flag in (False, True))
    ranks = [p.Polynomial.parse("rank", v) for v in SIMPLE] + list(map(compact, controls))
    problems = []
    if None in ranks:
        problems.append("zero_fit")
    if len(set(ranks)) != 5:
        problems.append("expression_collision")
    count = differences(ranks, docs) if None not in ranks else []
    if any(n == 0 for i, j, n in count):
        problems.append("shortlist_collision")
    results = dict(formulas=[None if v is None else v.encode() for v in ranks],
                   weights=[list(z.weights) for z in controls], fixed=base_summary(docs, controls),
                   differences=count, orders=ORDERS, failures=problems)
    return results, controls, None if problems else common(ranks)


class Scores:
    """Share scores across permutations. The only targets available here are teaching examples."""

    def __init__(self, docs, wave):
        lists.fit_set(docs)
        need(type(wave) is tuple and len(wave) == 24)
        need(all(type(v) is int and type(ex) is Example for v, ex in wave))
        self.docs, self.wave = docs, wave
        self.table = {}

    def score(self, program):
        rank = program.rank
        if rank not in self.table:
            prior = lists.prior(rank, self.docs)
            self.table[rank] = tuple((lists.support(rank, pair.support, prior),
                                     (lists.shortlist(rank, pair.target.document) & pair.target.mask).bit_count())
                                     for _, pair in self.wave)
        return self.table[rank]

    def one(self, programs, pair):
        need(type(pair) is int and 0 <= pair < 24)
        rows = [self.score(r)[pair] if r is not None else (None, None) for r in programs]
        return tuple(zip(*rows, strict=True))
