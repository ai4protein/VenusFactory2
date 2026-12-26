"""Independent replay of publication-code recovery from already ordered cohorts.

No production scorer, archive or network dependency. The caller supplies the
source-specific split. These projections do not contain the source identities
needed to reconstruct the six source rosters or the within-source hash order.
"""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from math import log
import re
from typing import NamedTuple


CODES = ("EXP", "IDA", "IPI", "IMP", "IGI")
METHODS = ("coverage", "idf_coverage", "word_lift", "tf_lift",
           "tfidf_centroid", "bm25_lift", "bigram_lift", "trigram_lift",
           "rrf_coverage", "rrf_lift", "rrf_centroid_bm25", "rrf_ngrams",
           "rrf_words", "rrf_multiscale", "rrf_coverage_ngrams", "rrf_all")
MERGES = ((1, 2), (3, 4), (5, 6), (7, 8), (1, 2, 3, 4, 5, 6),
          (4, 6, 7, 8), (2, 7, 8), (1, 2, 3, 4, 5, 6, 7, 8))
TIES = ("any", "first", "top_ten", "cutoff", "all")
MIN_GROUPS = 300
SIZE = 25


def _require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _inventory(training, groups, titles, labels, rows):
    _require(type(training) is list and training and type(groups) is list and len(groups) >= MIN_GROUPS
             and all(type(g) is list and len(g) == 150 for g in groups), "Incomplete cohort")
    _require(isinstance(titles, dict) and isinstance(labels, dict)
             and type(rows) is list and len(rows) == len(groups), "Incomplete inputs")
    ids, seen = set(), set()
    for block in [training, *groups]:
        for p in block:
            _require(type(p) is str and re.fullmatch("[1-9][0-9]*", p) and p not in ids,
                     "Invalid or repeated identifier")
            title = titles.get(p)
            _require(type(title) is str and title == title.casefold()
                     and re.fullmatch(r"[^\W_]+(?: [^\W_]+)*", title) and title not in seen,
                     "Missing, noncanonical or repeated normalized title")
            _require(isinstance(labels.get(p), (set, frozenset))
                     and labels[p].issubset(CODES), "Missing or invalid publication code set")
            ids.add(p)
            seen.add(title)
    for i, row in enumerate(rows, 1):
        _require(type(row) is dict and set(row) == {"topic", "reviews"}
                 and type(row["topic"]) is int and row["topic"] == i, "Incorrect group index")
        queries = row["reviews"]
        _require(type(queries) is list and len(queries) == 10 and all(
            type(q) is list and len(q) == 3 and all(
                type(v) is list and len(v) == 16 and all(
                    type(s) is int and s in range(0, 10001, 1000) for s in v) for v in q)
            for q in queries), "Expected 10 by 3 by 16 integer credits")


class _Model(NamedTuple):
    n: int
    length: int
    totals: tuple
    tables: tuple


def _tokens(title):
    words = title.split()
    pairs = set(zip(words, words[1:]))
    triples = set(zip(title, title[1:], title[2:]))
    return words, pairs, triples


def _learn(training, titles, labels):
    # Keep zero-code publications in N, M, and every document-frequency denominator.
    n = len(training)
    length = 0
    counts = [defaultdict(lambda: [0]*6) for _ in range(3)]
    totals = Counter()
    for p in training:
        totals.update(labels[p])
        present = [j for j, code in enumerate(CODES, 1) if code in labels[p]]
        words, pairs, triples = _tokens(titles[p])
        length += len(words)
        for table, terms in zip(counts, (set(words), pairs, triples)):
            for term in terms:
                frequencies = table[term]
                frequencies[0] += 1
                for j in present:
                    frequencies[j] += 1
    members = tuple(totals[k] for k in CODES)
    fitted = []
    for kind, table in enumerate(counts):
        retained = {}
        for term, (d, *hits) in table.items():
            if d < 2:
                continue
            enrichment = tuple(round(1_000_000*log((n*h+4*d)/(d*(m+4))))
                               for h, m in zip(hits, members))
            if kind == 0:
                idf = round(1_000_000*log((n+1)/(d+1)))
                retained[term] = (idf, hits, enrichment)
            else:
                retained[term] = enrichment
        fitted.append(retained)
    return _Model(n, length, members, tuple(fitted))


def _vectors(model, title):
    words, pairs, triples = _tokens(title)
    lexicon, bigrams, trigrams = model.tables
    m = len(words)
    features = [(freq, *lexicon[w]) for w, freq in Counter(words).items() if w in lexicon]
    norm = max(1, sum((freq*idf)**2 for freq, idf, _, _ in features))

    def averages(terms, table):
        rows = [table[t] for t in terms if t in table]
        return [sum(col)//len(rows) for col in zip(*rows)] if rows else [0]*5

    pair, char = averages(pairs, bigrams), averages(triples, trigrams)
    scores = []
    for j in range(5):
        coverage = weight = signed = tf = dot = saturated = 0
        for f, idf, hits, enrichment in features:
            lift = enrichment[j]
            if hits[j] >= 2 and lift > 0:
                coverage += 1
                weight += idf
            signed += lift
            tf += f*lift
            dot += f*idf*idf*hits[j]
            saturated += (22*f*model.length*max(0, lift))//((10*f+3)*model.length+9*model.n*m)
        scores.append((coverage, weight, signed, tf//m, dot*dot//norm, saturated, pair[j], char[j]))
    return scores


def _heads(documents, counts):
    """One query, 25 feature vectors ordered by the caller's fixed hash tie order."""
    _require(len(documents) == SIZE and all(len(doc) == 8 for doc in documents), "Bad feature matrix")
    points = [[0]*SIZE for _ in range(9)]
    heads = []
    for method in range(16):
        if method < 8:
            values = [doc[method] for doc in documents]
        else:
            selected = MERGES[method-8]
            values = [sum(points[a][j] for a in selected) for j in range(SIZE)]
        # Python's stable descending sort preserves earlier positions on exact ties.
        order = sorted(range(SIZE), key=values.__getitem__, reverse=True)
        if method < 8:
            for rank, j in enumerate(order, 1):
                points[method+1][j] = 10**9//(60+rank)
        ordered = [values[j] for j in order]
        stats = counts[method]
        stats["any"] += len(set(values)) < SIZE
        stats["first"] += ordered[0] == ordered[1]
        stats["top_ten"] += len(set(ordered[:10])) < 10
        stats["cutoff"] += ordered[9] == ordered[10]
        stats["all"] += ordered[0] == ordered[-1]
        heads.append(order[:10])
    return heads


def verify(training, groups, titles, labels, rows):
    """Compare every archived cell with its numerical replay, returning aggregates only."""
    _inventory(training, groups, titles, labels, rows)
    model = _learn(training, titles, labels)
    ties = [Counter() for _ in METHODS]
    hits = {code: [0]*16 for code in CODES}
    coverage, pools_with_code = Counter(), Counter()
    empty = 0
    for group, (identifiers, row) in enumerate(zip(groups, rows, strict=True), 1):
        for pool in range(6):
            block = identifiers[SIZE*pool:SIZE*(pool+1)]
            vectors = [_vectors(model, titles[p]) for p in block]
            heads = [_heads(query, ties) for query in zip(*vectors, strict=True)]
            # Pool labels are consulted for credit only after completing all orders.
            empty += sum(not labels[p] for p in block)
            for j, code in enumerate(CODES):
                members = {i for i, p in enumerate(block) if code in labels[p]}
                coverage[code] += len(members)
                pools_with_code[code] += bool(members)
                observed = row["reviews"][5*(pool//3)+j][pool%3]
                for method, selected in enumerate(heads[j]):
                    count = len(members.intersection(selected))
                    _require(observed[method] == 1000*count,
                             f"Credit mismatch in group {group}, pool {pool+1}, query {j+1}, method {method+1}")
                    hits[code][method] += count
    pools = 6*len(groups)
    queries = pools*5
    by_method = {m: {field: dict(count=c[field], fraction=c[field]/queries) for field in TIES}
                 for m, c in zip(METHODS, ties)}
    by_code = {code: dict(training=model.totals[j], evaluated=coverage[code],
                          pools_with_code=pools_with_code[code], top_ten_hits=hits[code])
               for j, code in enumerate(CODES)}
    body = json.dumps(rows, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return dict(groups=len(groups), training=len(training), evaluated=pools*SIZE, pools=pools,
                training_empty=sum(not labels[p] for p in training), evaluated_empty=empty,
                methods=list(METHODS), by_code=by_code, pool_queries=queries, checked_cells=queries*16,
                ties=by_method, rows_sha256=sha256(body).hexdigest())
