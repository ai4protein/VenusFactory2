"""Title-only ranking for five publication-level curation evidence codes.

The caller provides the training and assessment split. No data are acquired
here. Empty code sets count toward the training background and earn no hits.
"""
from collections import Counter
from math import log
import re

from scripts.evidence_lab import operator_panel as base


CODES = ("EXP", "IDA", "IPI", "IMP", "IGI")
METHODS = base.METHODS
FUSIONS = base.FUSIONS
GROUP = 150
POOL = 25


def _labels(labels, pid):
    if pid not in labels:
        raise ValueError("Missing publication label set")
    values = labels[pid]
    if not isinstance(values, (set, frozenset)) or not values.issubset(CODES):
        raise ValueError("Invalid publication label set")
    return values


def _validate(training, groups, titles, labels):
    if (not isinstance(training, list) or not training or not isinstance(groups, list) or not groups
            or not isinstance(titles, dict) or not isinstance(labels, dict)):
        raise ValueError("Expected nonempty training and assessment partitions and lookup tables")
    if any(not isinstance(g, list) or len(g) != GROUP for g in groups):
        raise ValueError("Every assessment group must contain exactly 150 publications")
    seen_ids, seen_titles = set(), set()
    for partition in (training, *groups):
        for pid in partition:
            if type(pid) is not str or not re.fullmatch("[1-9][0-9]*", pid):
                raise ValueError("Expected canonical PMID strings")
            if pid in seen_ids:
                raise ValueError("Repeated PMID across or within partitions")
            title = titles.get(pid)
            if type(title) is not str or not title or base._normal(title) != title:
                raise ValueError("Missing or noncanonical title")
            if title in seen_titles:
                raise ValueError("Repeated title across or within partitions")
            seen_ids.add(pid)
            seen_titles.add(title)


def _features(rows, totals, kind):
    """Use the original document frequency and smoothing with five columns."""
    frequency = {}
    for title, active in rows:
        for term in base._terms(title, kind):
            counts = frequency.get(term)
            if counts is None:
                counts = frequency[term] = [0]*(1+len(CODES))
            counts[0] += 1
            for i in active:
                counts[i+1] += 1
    n = len(rows)
    table = {}
    for term, counts in frequency.items():
        df = counts[0]
        if df < 2:
            continue
        hits = tuple(counts[1:])
        weights = tuple(round(base.SCALE*log((n*h+4*df)/(df*(total+4))))
                        for h, total in zip(hits, totals, strict=True))
        if kind == "word":
            table[term] = round(base.SCALE*log((n+1)/(df+1))), hits, weights
        else:
            table[term] = weights
    return table


def _fit(training):
    totals = [0]*len(CODES)
    rows, tokens = [], 0
    for title, codes in training:
        active = tuple(i for i, code in enumerate(CODES) if code in codes)
        for i in active:
            totals[i] += 1
        rows.append((title, active))
        tokens += len(title.split())
    if not tokens:
        raise ValueError("Empty training set")
    return base._Index(len(rows), tokens, *(_features(rows, totals, k) for k in ("word", "pair", "char")))


def _scores(model, title):
    """Eight integer scores per code with the original order of rounding."""
    rows = [[0]*8 for _ in CODES]
    counts = Counter(title.split())
    length, norm = counts.total(), 0
    for term, tf in counts.items():
        if term not in model.words:
            continue
        idf, hits, lift = model.words[term]
        norm += (tf*idf)**2
        numerator = 22*tf*model.tokens
        denominator = (10*tf+3)*model.tokens+9*model.n*length
        for vector, n, w in zip(rows, hits, lift, strict=True):
            if w > 0:
                if n >= 2:
                    vector[0] += 1
                    vector[1] += idf
                vector[5] += numerator*w//denominator
            vector[2] += w
            vector[3] += tf*w
            vector[4] += tf*idf**2*n
    for vector in rows:
        vector[3] //= max(1, length)
        vector[4] = vector[4]**2//max(1, norm)
    for column, kind, table in ((6, "pair", model.bigrams), (7, "char", model.trigrams)):
        support = 0
        for term in base._terms(title, kind):
            if term in table:
                support += 1
                for vector, w in zip(rows, table[term], strict=True):
                    vector[column] += w
        for vector in rows:
            vector[column] //= max(1, support)
    return rows


def _top_ten(model, pool):
    """Preassigned order resolves ties in base rankings and reciprocal rank fusions."""
    if len(pool) < 10:
        raise ValueError("Incomplete top ten")
    scores = [_scores(model, title) for title in pool]
    indices = range(len(pool))
    output = []
    for k in range(len(CODES)):
        points = [[0]*len(pool) for _ in range(8)]
        heads = []
        for j, weights in enumerate(points):
            order = sorted(indices, key=lambda i: -scores[i][k][j])
            heads.append(order[:10])
            for position, i in enumerate(order, 1):
                weights[i] = 10**9//(60+position)
        for component in FUSIONS:
            fused = [sum(points[j][i] for j in component) for i in indices]
            heads.append(sorted(indices, key=lambda i: -fused[i])[:10])
        output.append(heads)
    return output


def rank(training, groups, titles, labels):
    """Return ordered numerical rows with 10 queries, 3 pools and 16 methods.

    Groups are already complete and ordered by the caller. The first five queries
    score the first 75 publications in CODES order. The second five use the last
    75 in the same order. Unassigned lookup entries cannot enter a fit or a score.
    """
    _validate(training, groups, titles, labels)
    model = _fit((titles[p], _labels(labels, p)) for p in training)
    output = []
    for topic, group in enumerate(groups, 1):
        reviews = []
        for start in (0, 3*POOL):
            half = [[] for _ in CODES]
            for offset in range(start, start+3*POOL, POOL):
                ids = group[offset:offset+POOL]
                heads = _top_ten(model, [titles[p] for p in ids])
                # No assessment label is read before the pool rankings are complete.
                annotations = [_labels(labels, p) for p in ids]
                for code, query, methods in zip(CODES, half, heads, strict=True):
                    query.append([1000*sum(code in annotations[i] for i in top) for top in methods])
            reviews.extend(half)
        output.append(dict(topic=topic, reviews=reviews))
    return output
