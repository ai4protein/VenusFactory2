"""Audit title-to-credit conversion for the two external citation panels.

Receipt validation, historical exclusion construction and first-stage text
ranks are shared. Pool assignment checks, rank fusion, top-ten selection and
all numerical comparisons are independent of the production panel scorer.
"""
from __future__ import annotations

from collections import Counter
from hashlib import sha256
from heapq import nlargest
from itertools import combinations
import json
from pathlib import Path

from scripts.evidence_lab import direct_panels, relish_corpus


_BASE = ("bm25", "coverage", "trigram", "tfidf", "jaccard")
# Coverage anchor, full fusion, four other singletons and all ten pairs.
_SETS = ((1,), (0, 1, 2, 3, 4), (0,), (2,), (3,), (4,), *combinations(range(5), 2))


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _encode(value):
    return json.dumps(value, allow_nan=False, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")).encode("utf8")


def _digest(value):
    return sha256(_encode(value)).hexdigest()


def _assignment(parts, meta):
    groups, queries, titles, owner = parts
    _require(groups and len(groups) == meta["topics"] and len(queries) == meta["reviews"]
             and len(titles) == meta["candidates"] and titles.keys() == owner.keys(),
             "Inconsistent source counts")
    _require(meta["titles_sha256"] == _digest([queries, titles])
             and meta["assignment_sha256"] == _digest([groups, owner]),
             "Unmatched title or assignment digest")
    weights = [[int(j in active) for j in range(5)] for active in _SETS]
    _require(meta["methods"] == list(_BASE) and tuple(relish_corpus.METHODS) == _BASE
             and _encode(meta["weights"]) == _encode(weights), "Ranker order mismatch")
    distinct = set(queries.values()) | set(titles.values())
    _require(len(distinct) == len(queries)+len(titles) and all(distinct)
             and not queries.keys() & titles.keys(), "Repeated or missing document")
    by_review = Counter(owner.values())
    _require(set(by_review) == set(queries) and min(by_review.values()) >= 30,
             "Unusable review bibliography")
    seen_queries, seen_candidates, sizes = set(), set(), []
    for seeds, pools in groups:
        _require(len(seeds) == len(set(seeds)) == 6 and not seen_queries.intersection(seeds)
                 and set(seeds) <= queries.keys(), "Review group mismatch")
        seen_queries.update(seeds)
        _require(len(pools) == 9 and min(map(len, pools)) >= 20, "Malformed pool count or size")
        members = [p for pool in pools for p in pool]
        _require(len(members) == len(set(members)) and not seen_candidates.intersection(members)
                 and all(owner.get(p) in seeds for p in members), "Candidate reuse or wrong owner")
        seen_candidates.update(members)
        sizes.append(list(map(len, pools)))
        # Reconstruct each item's expected pool index and within-pool order.
        sequence = sorted(members, key=lambda p: sha256(b"vf-trial-pool|"+p.encode("ascii")).digest())
        for j, pool in enumerate(pools):
            expected = sorted(sequence[j::9], key=lambda p: sha256(b"vf-trial-tie|"+p.encode("ascii")).digest())
            _require(pool == expected, "Incorrect pool assignment or tie order")
    _require(seen_queries == set(queries) and seen_candidates == set(titles)
             and meta["pool_sizes"] == sizes, "Incomplete or inconsistent coverage")
    return {int(p) for p in seen_queries | seen_candidates}, distinct


def _top_tens(ranks, size):
    """Select by integer reciprocal ranks. A smaller input index wins a tie."""
    valid = list(range(1, size+1))
    _require(size >= 20 and len(ranks) == 5
             and all(all(type(x) is int for x in column) and sorted(column) == valid
                     for column in ranks), "Invalid component ranks")
    reciprocal = [0] + [1_000_000_000 // (rank+60) for rank in valid]
    columns = [[reciprocal[rank] for rank in column] for column in ranks]
    for active in _SETS:
        total = [0]*size
        for j in active:
            for i, score in enumerate(columns[j]):
                total[i] += score
        yield nlargest(10, range(size), key=lambda i: (total[i], -i))


def _audit(year, source, stored):
    meta, parts, used, _ = source
    _require(type(stored) is dict and set(stored) == {"meta", "rows"}
             and _encode(meta) == _encode(stored["meta"]), "Unexpected panel metadata")
    _require(_assignment(parts, meta) == used, "Used-document inventory mismatch")
    groups, queries, titles, owner = parts
    rows = stored["rows"]
    _require(type(rows) is list and len(rows) == len(groups), "Missing numerical groups")
    trace, count = sha256(), 0
    for topic, ((seeds, pools), row) in enumerate(zip(groups, rows, strict=True), 1):
        _require(type(row) is dict and set(row) == {"topic", "reviews"}
                 and type(row["topic"]) is int and row["topic"] == topic
                 and type(row["reviews"]) is list and len(row["reviews"]) == 6,
                 "Invalid numerical topic")
        for i, seed in enumerate(seeds):
            review = row["reviews"][i]
            _require(type(review) is list and len(review) == 9, "Invalid review shape")
            for j, pool in enumerate(pools):
                vector = review[j]
                _require(type(vector) is list and len(vector) == 16
                         and all(type(v) is int and 0 <= v <= 10000 and v % 1000 == 0 for v in vector),
                         "Invalid credit vector")
                ranks = relish_corpus.ranks(queries[seed], [titles[p] for p in pool])
                for k, selected in enumerate(_top_tens(ranks, len(pool))):
                    winners = [pool[index] for index in selected]
                    credit = Counter(owner[p] for p in winners)[seed]*1000
                    _require(credit == vector[k],
                             f"Credit mismatch in {year} group {topic} query {i} pool {j} method {k}")
                    # An aggregate audit trail without exposing titles or identifiers.
                    trace.update(_encode([year, topic, i, j, k, winners])+b"\n")
                    count += 1
    _require(count == len(groups)*6*9*16, "Incomplete numerical audit")
    return dict(topics=len(groups), reviews=len(queries), candidates=len(titles),
                query_pools=count//16, scores=count, top_ten_entries=count*10,
                top_ten_sha256=trace.hexdigest(), rows_sha256=_digest(rows))


def verify(folder, panel):
    """Rebuild both inventories from local receipts and verify every stored score."""
    _require(type(panel) is dict and set(panel) == {"2023", "2022"}, "Expected both panels")
    folder = Path(folder)
    history = direct_panels._history(folder)
    first = direct_panels._year(folder, "2023", history)
    extended, all_first = direct_panels._extend(history, first[3])
    second = direct_panels._year(folder, "2022", extended)
    _require(all(extended[j] == history[j] | all_first[j] and first[2][j] <= all_first[j]
                 and not first[2][j] & history[j] for j in (0, 1)), "Incomplete exclusion inventory")
    overlap = {f"overlap_{name}_{field}": len(second[2][j] & inventory[j])
               for name, inventory in (("full2023", all_first), ("used2023", first[2]),
                                       ("history", extended))
               for j, field in enumerate(("id", "title"))}
    _require(not any(overlap.values()) and _encode(overlap) == _encode(
        json.loads(second[3][3]["overlap.json"])), "Cross-year overlap or incorrect overlap receipt")
    return {"2023": _audit("2023", first, panel["2023"]),
            "2022": _audit("2022", second, panel["2022"])}
