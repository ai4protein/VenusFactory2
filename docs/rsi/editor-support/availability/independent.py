"""Offline check of anonymous article inventories and aggregate availability.

Inputs are the caller's projected sets, not the source archive. The protocol
and archive fields are checked against the recorded identifiers. The projected
bytes and all aggregate counts are recomputed. No identifier is reported.
"""
from hashlib import sha256
import json


_PLAN = "f54db2d9e50ab3db3943685d1b53c08541de0e56a48a79f622b7ca813fc48abe"
_ARCHIVE = "5ab00c920b5e79f8647747cf6fe10a823d2a29a3b081c48f2f515d99bf5e8311"
_LIMITS = (1, 3, 6, 9, 18, 36, 90)


def _check(condition, field):
    if not condition:
        raise ValueError("Inventory mismatch: " + field)


def _compare(expected, actual, location):
    """Reject missing, extra and type-coerced fields, including True for 1."""
    _check(type(actual) is type(expected), location)
    if isinstance(expected, dict):
        _check(expected.keys() == actual.keys(), location + " fields")
        return sum(_compare(v, actual[k], location + "." + k) for k, v in expected.items())
    _check(expected == actual, location)
    return int(type(expected) is int)


def _network(pairs):
    """Traverse a question/article bipartite graph without constructing cliques."""
    questions, articles = {}, {}
    for q, p in pairs:
        questions.setdefault(q, set()).add(p)
        articles.setdefault(p, set()).add(q)
    unseen = set(questions)
    visited = set()
    parts = []
    while unseen:
        root = unseen.pop()
        queue, group = [root], {root}
        while queue:
            for article in questions[queue.pop()]:
                if article in visited:
                    continue
                visited.add(article)
                fresh = articles[article] & unseen
                unseen.difference_update(fresh)
                queue.extend(fresh)
                group.update(fresh)
        parts.append(group)
    return questions, articles, parts


def _categories(neighborhood, ids, names, known):
    papers = set(neighborhood)
    old = papers & ids
    shared = {p for p in papers if len(neighborhood[p]) >= 2}
    requested = papers - shared - old
    _check(known.keys() <= requested, "unrequested title")
    by_title = {}
    for p, fingerprint in known.items():
        by_title.setdefault(fingerprint, set()).add(p)
    historical, repeated, eligible = set(), set(), set()
    for fingerprint, members in by_title.items():
        if fingerprint in names:
            historical.update(members)
        elif len(members) == 1:
            eligible.update(members)
        else:
            repeated.update(members)
    groups = dict(history=old, shared=shared-old, missing=requested-known.keys(),
                  historical_title=historical, duplicate_title=repeated, eligible=eligible)
    _check(sum(map(len, groups.values())) == len(papers) and
           set().union(*groups.values()) == papers, "exclusion partition")
    return groups, len(requested), len(shared)


def _summary(network, categories, full):
    questions, articles, parts = network
    # Count each occurrence of an identifier once per represented question.
    counts = {}
    for reason, population in categories.items():
        occurrences = sum(len(articles[p]) for p in population & articles.keys())
        if occurrences:
            counts[reason] = occurrences
    sizes = {q: len(group & categories["eligible"]) for q, group in questions.items()}
    levels = {}
    for cutoff in _LIMITS:
        above = {q for q in questions if sizes[q] >= cutoff}
        # The pooled component survives removal of an intervening question.
        represented = [len(part & above) for part in full if not above.isdisjoint(part)]
        _check(sum(represented) == len(above), "component coverage")
        levels[str(cutoff)] = dict(n=len(above), components=len(represented),
                                   largest=max(represented, default=0))
    pairs = sum(map(len, questions.values()))
    _check(pairs == sum(counts.values()), "pair attribution")
    return dict(questions=len(questions), pairs=pairs, papers=len(articles),
                raw_components=len(parts), largest=max(map(len, parts), default=0),
                exclusions=counts, at_least=levels)


def verify(banks, ids, names, known, result):
    """Check caller-supplied anonymous projections and return only check counts."""
    _check(set(banks) == {"a", "b", "union"}, "bank names")
    _check(all(isinstance(v, (set, frozenset)) for v in banks.values()), "pair sets")
    _check(banks["union"] == banks["a"] | banks["b"], "pooled population")
    _check(all(type(q) is int and type(p) is str and p.isascii() and p.isdecimal()
               for q, p in banks["union"]), "question/article format")
    _check(isinstance(ids, (set, frozenset)) and all(type(p) is str for p in ids),
           "historical identifiers")
    _check(isinstance(names, (set, frozenset)) and
           all(type(t) is bytes and t for t in names), "historical title digests")
    _check(type(known) is dict and all(type(t) is bytes and t for t in known.values()),
           "recovered title digests")
    canonical = json.dumps({k: sorted(banks[k]) for k in sorted(banks)},
                           separators=(",", ":")).encode("ascii")
    pool = _network(banks["union"])
    reasons, queries, shared = _categories(pool[1], ids, names, known)
    reports = {}
    for k in ("a", "b", "union"):
        reports[k] = _summary(pool if k == "union" else _network(banks[k]), reasons, pool[2])
    overlap = reports["a"]["pairs"] + reports["b"]["pairs"] - reports["union"]["pairs"]
    expected = dict(plan=_PLAN, archive=_ARCHIVE, projection=sha256(canonical).hexdigest(),
                    historical_ids=len(ids), historical_titles=len(names), title_queries=queries,
                    recovered=len(known), shared_papers=shared, both_categories=overlap,
                    banks=reports)
    checked = _compare(expected, result, "availability")
    return dict(verified=True, projection_verified=True, integer_fields=checked,
                banks=len(reports), threshold_rows=len(reports)*len(_LIMITS))
