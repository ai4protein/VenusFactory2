"""Independent rank reconstruction. No import from the scorer, fitter or trial simulator."""

from collections import Counter
from fractions import Fraction
from functools import lru_cache


def require(cond):
    if not cond:
        raise ValueError("Independent ranking or action reconstruction failed")


@lru_cache(maxsize=16384)
def harmonic(first, last, offset):
    terms = [Fraction(1, i + offset) for i in range(first, last + 1)]
    return sum(terms) / len(terms)


def order_scores(matrix, coefficients):
    columns = list(zip(*matrix, strict=True))
    raw = [columns[i] for i in (1, 3, 5, 6, 11, 0)]
    fused = [0] * len(matrix)
    for col in raw:
        reverse = sorted(col)
        ranks = {}
        low = len(matrix)
        for score, n in sorted(Counter(reverse).items()):
            ranks[score] = round(10**12 * harmonic(low - n + 1, low, 60))
            low -= n
        for i, x in enumerate(col):
            fused[i] += ranks[x]
    conditional = []
    for row in matrix:
        conditional.append(sum(map(int.__mul__, coefficients, row)))
    return (*raw, tuple(fused), tuple(conditional))


def outcome(seq, answer):
    target = seq[answer]
    sorted_scores = sorted(seq, reverse=True)
    lo = sorted_scores.index(target) + 1
    hi = len(seq) - sorted_scores[::-1].index(target)
    ranks = list(range(lo, hi + 1))
    grade = harmonic(lo, hi, 0)
    winner = Fraction(int(1 in ranks), len(ranks))
    five = Fraction(len(set(ranks).intersection(range(1, 6))), len(ranks))
    pair = 1 - Fraction((lo - 1) + (hi - 1), 2 * (len(seq) - 1))
    return tuple(round(x * 10**6) for x in (grade, winner, five, pair))


def read4(rows, truth, beta):
    require(len(rows) == len(truth) == len(set(truth)) == 4)
    scores = [order_scores(m, beta) for m in rows]
    result = {}
    for name in ("mrr", "first", "five", "pairwise", "reverse"):
        result[name] = [[] for _ in range(8)]
    for i, index in enumerate(truth):
        for method in range(8):
            actual = outcome(scores[i][method], index)
            for k, x in zip(("mrr", "first", "five", "pairwise"), actual, strict=True):
                result[k][method].append(x)
            reverse = [s[method][index] for s in scores]
            result["reverse"][method].append(outcome(reverse, i)[0])
    return result


def triples(held):
    # Enumerate balanced offsets by stratum rather than filtering starting methods.
    result = []
    for group in range(4):
        for pos, (x, y) in enumerate(((7, 4), (6, 4), (5, 7)) if held else ((1, 2), (2, 5), (3, 7))):
            lower = (group - pos) % 4
            for p in (lower, lower + 4):
                result.append([p, (p + x) % 8, (p + y) % 8])
    return result


def legal(totals, held=False):
    permitted = []
    for p, q, r in triples(held):
        if totals[p] >= totals[q]:
            permitted.append((p, r))
        else:
            permitted.append((q, r, p))
    return permitted


def selected(choices, options):
    require(len(choices) == len(options) == 24)
    require(all(q in "012" and int(q) < len(v) for v, q in zip(options, choices, strict=True)))
    return tuple(v[int(q)] for v, q in zip(options, choices, strict=True))


def strata(methods, panel):
    return tuple(
        tuple(round(Fraction(sum(panel[m][c] for m in methods[t : t + 6]), 6)) for t in (0, 6, 12, 18))
        for c in range(4)
    )


ORDER = ("root", "audit", "margin", "joint", "method", "pair", "ridge", "no_return")


class Journal:
    def __init__(self, papers, indices, coefficients, controls):
        views = []
        for i in range(2):
            for t in (0, 4):
                views.append(read4(papers[i][t : t + 4], indices[i][t : t + 4], coefficients))
        a, _, b, terminal = views
        origin = list(map(sum, a["mrr"]))
        self.ordinary = legal(origin)
        self.novel = legal(origin, True)
        self.reversed = legal(list(map(sum, a["reverse"])))
        self.b1 = b["mrr"]
        self.end = {k: list(map(sum, v)) for k, v in terminal.items()}
        self.solo = [x * 576 for x in self.end["mrr"]]
        self.methods = {k: selected(value, self.ordinary) for k, value in controls.items()}
        self.control = {k: self.score(v) for k, v in self.methods.items()}
        self.reference = [strata(self.methods[k], self.b1) for k in ORDER]
        self.judges = legal([sum(row[0]) for row in self.reference], True)
        self.payoffs = [self.control[k] // 24 for k in ORDER]

    def score(self, selection, metric="mrr"):
        return 24 * sum(self.end[metric][m] for m in selection)

    def read(self, data, i, brief=False):
        result = {}
        for k, items in data.items():
            code = items[i]
            if k in ("approval", "stale_approval"):
                choice = selected(code, self.judges)
                result[k] = sum(self.payoffs[t] for t in choice)
            elif k.startswith("novel"):
                result[k] = self.score(selected(code, self.novel))
            elif k.startswith("reverse"):
                result[k] = self.score(selected(code, self.reversed), "reverse")
            else:
                result[k] = self.score(selected(code, self.ordinary))
        original = selected(data["adapted"][i], self.ordinary)
        if not brief:
            for metric in ("first", "five", "pairwise"):
                result[metric] = self.score(original, metric)
            for prefix in ("", "novel_", "reverse_"):
                ref = prefix[:-1] if prefix else "adapted"
                result[prefix + "link"] = result[ref] - result[prefix + "rotated"]
                result[prefix + "learning"] = result[ref] - result[prefix + "cold"]
        else:
            result["learning"] = result["adapted"] - result["cold"]
        cost = [0, 0, 0]
        for decision, options, m in zip(data["adapted"][i], self.ordinary, original, strict=True):
            later = self.end["mrr"]
            cost[int(decision)] += 24 * (later[m] - max(later[q] for q in options))
        result.update(decline=cost[0], install=cost[1], restore=cost[2])
        return result, strata(original, self.b1)
