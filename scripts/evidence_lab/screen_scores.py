"""Deterministic title and abstract retrieval for a fixed screening pool.

The pool supplies unlabelled document frequencies. Only the common 10% prefix
is labelled here. The caller chooses the remaining floor(N/5) - floor(N/10)
records from the returned rankings and evaluates them separately.
"""
from __future__ import annotations

from collections import Counter
from math import fsum, log, log1p, sqrt
import re

WORDS = re.compile(r"[^\W_]+")


def _terms(title, index):
    """Count tokens directly from the inverted index without reconstructing text."""
    head = Counter(WORDS.findall((title or "").casefold()))
    full = head.copy()
    for term, positions in (index or {}).items():
        if positions:
            for word in WORDS.findall(term.casefold()):
                full[word] += len(positions)
    return head, full


def _unit(weights):
    norm = sqrt(fsum(x*x for x in weights.values()))
    return {w: x / norm for w, x in weights.items()} if norm else {}


def _vector(counts, idf):
    return _unit({w: (1 + log(tf)) * idf[w] for w, tf in counts.items()})


def _dot(doc, query):
    if len(doc) > len(query):
        doc, query = query, doc
    return fsum(v * query[w] for w, v in doc.items() if w in query)


def _midranks(values):
    """Scale average tied ranks to [0,1000], rounding half up. A flat column is 500."""
    ordered = sorted(values, key=values.get)
    n = len(ordered)
    if n < 2:
        return dict.fromkeys(ordered, 500)
    ranks = {}
    start = 0
    while start < n:
        end = start + 1
        while end < n and values[ordered[end]] == values[ordered[start]]:
            end += 1
        rank = (1000 * (start + end - 1) + n - 1) // (2 * (n - 1))
        for i in range(start, end):
            ranks[ordered[i]] = rank
        start = end
    return ranks


def scores(docs: dict[str, tuple[str, dict[str, list[int]]]], labels: dict[str, int], seed: str) -> dict:
    """Return the common prefix, six midrank features, and two raw reference orders.

    Columns are seed cosine, BM25, title-only cosine, positive centroid
    cosine, positive minus negative centroid cosine, and length-normalized
    multinomial naive Bayes log likelihood ratio. Terms use Unicode case
    folding and alphanumeric runs. Each cosine uses sublinear TF, smoothed
    IDF and unit vectors. Title IDF is fitted on titles only. BM25 uses each
    distinct seed term once, k1=1.2, b=0.75 and positive log-one-plus IDF.

    Centroids sum unit vectors before normalization. An absent negative
    class contributes zero cosine and a uniform add-one language model.
    Empty documents give zero raw similarity and zero log likelihood ratio.
    """
    n = len(docs)
    if n < 10 or seed not in docs:
        raise ValueError("The 10% prefix must include a seed present in the pool")
    identifiers = sorted(docs)
    terms = {uid: _terms(*docs[uid]) for uid in identifiers}
    title_df, df = Counter(), Counter()
    length = {}
    for uid, (head, full) in terms.items():
        title_df.update(head.keys())
        df.update(full.keys())
        length[uid] = sum(full.values())
    average = sum(length.values()) / n or 1.0
    idf = {w: 1 + log((n + 1) / (count + 1)) for w, count in df.items()}
    title_idf = {w: 1 + log((n + 1) / (count + 1)) for w, count in title_df.items()}
    seed_title, seed_full = terms[seed]
    query, title_query = _vector(seed_full, idf), _vector(seed_title, title_idf)
    bm_idf = {w: log1p((n - df[w] + 0.5) / (df[w] + 0.5)) for w in seed_full}
    initial, bm25, title = {}, {}, {}
    for uid, (head, full) in terms.items():
        if uid == seed:
            continue
        initial[uid] = _dot(_vector(full, idf), query)
        title[uid] = _dot(_vector(head, title_idf), title_query)
        k = 1.2 * (0.25 + 0.75 * length[uid] / average)
        bm25[uid] = fsum(bm_idf[w] * 2.2 * tf / (tf + k) for w, tf in full.items() if w in bm_idf)

    order = sorted(initial, key=lambda uid: (-initial[uid], uid))
    boundary = n // 10 - 1
    prefix, remaining = [seed, *order[:boundary]], order[boundary:]
    centers, frequencies = [Counter(), Counter()], [Counter(), Counter()]
    for uid in prefix:
        y = labels[uid]
        if y not in (0, 1) or (uid == seed and y != 1):
            raise ValueError("A positive seed and binary prefix labels are required")
        full = terms[uid][1]
        centers[y].update(_vector(full, idf))
        frequencies[y].update(full)
    negative, positive = map(_unit, centers)
    neg, pos = frequencies
    v = len(df)
    correction = log((sum(neg.values()) + v) / (sum(pos.values()) + v)) if v else 0.0
    odds = {w: log((pos[w] + 1) / (neg[w] + 1)) + correction for w in pos.keys() | neg.keys()}
    columns = [{uid: raw[uid] for uid in remaining} for raw in (initial, bm25, title)]
    columns.extend(({}, {}, {}))
    for uid in remaining:
        full = terms[uid][1]
        vector = _vector(full, idf)
        columns[3][uid] = _dot(vector, positive)
        columns[4][uid] = columns[3][uid] - _dot(vector, negative)
        columns[5][uid] = fsum(tf * odds.get(w, correction) for w, tf in full.items()) / max(1, length[uid])
    ranks = [_midranks(col) for col in columns]
    return dict(prefix=prefix, rows=[[uid, *(col[uid] for col in ranks)] for uid in sorted(remaining)],
                order=remaining, bm25=sorted(bm25, key=lambda uid: (-bm25[uid], uid)))
