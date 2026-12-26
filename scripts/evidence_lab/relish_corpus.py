"""Frozen title rankings and an anonymous RELISH expert transfer panel."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
import json
from math import fsum, log1p, sqrt
from pathlib import Path

from . import attribution_corpus as text
from . import fetch_relish, relish_exclusions

BASE = Path(__file__).resolve().parents[2] / "docs/rsi/decision-memory"
METHODS = ("bm25", "coverage", "trigram", "tfidf", "jaccard")
MINIMUM = 20
CREDIT = dict(relevant=10000, partial=5000, irrelevant=0)


def ranks(query, titles):
    """Five lists of 1-based ranks aligned to the input (already in tie order).

    Query and titles must be normalized strings. No publication ID, annotation
    or corpus frequency outside this candidate set is used in scoring.
    """
    if not titles:
        raise ValueError("Missing candidate titles")
    terms = Counter(query.split())
    docs = [Counter(title.split()) for title in titles]
    n = len(docs)
    df = Counter(word for doc in docs for word in doc)
    idf = {w: log1p((n - df[w] + .5)/(df[w] + .5)) for w in df.keys() | terms.keys()}
    length = sum(doc.total() for doc in docs) / n or 1.
    grams = text._grams(query)
    gnorm = sum(x*x for x in grams.values())
    qnorm = fsum((v*idf[w])**2 for w, v in terms.items())
    values = []
    for title, doc in zip(titles, docs, strict=True):
        common = sorted(doc.keys() & terms.keys())
        k = 1.2*(.25 + .75*doc.total()/length)
        bm = fsum(idf[w]*2.2*doc[w]/(doc[w]+k) for w in common)
        g = text._grams(title)
        gden = gnorm * sum(x*x for x in g.values())
        tri = sum(g[w]*v for w, v in grams.items())/sqrt(gden) if gden else 0.
        denom = qnorm * fsum((v*idf[w])**2 for w, v in doc.items())
        tf = fsum((v*idf[w])*(doc[w]*idf[w]) for w, v in terms.items() if w in doc)
        union = len(terms) + len(doc) - len(common)
        values.append((bm, len(common), tri, tf/sqrt(denom) if denom else 0.,
                       len(common)/union if union else 0.))
    output = []
    for scores in zip(*values, strict=True):
        position = [0]*n
        for rank, index in enumerate(text._order(scores), 1):
            position[index] = rank
        output.append(position)
    return output


def _pid(value):
    if type(value) not in (str, int) or not str(value).isascii() or not str(value).isdecimal():
        return None
    number = int(value)
    return str(number) if number > 0 else None


def _digest(value):
    return sha256(value.encode("utf-8")).hexdigest()


def _identifiers(row, counts):
    """Flatten all categories before deciding what is eligible or in which order."""
    pool = set()
    for group in row["response"].values():
        for value in group:
            item = _pid(value)
            if not item:
                counts["invalid"] += 1
            elif item in pool:
                counts["repeated"] += 1
            else:
                pool.add(item)
    return pool


def _families(retained, titles):
    parents, links = {seed: seed for seed in retained}, {}

    def root(x):
        while x != parents[x]:
            parents[x] = parents[parents[x]]
            x = parents[x]
        return x

    for seed, (items, _) in retained.items():
        for key in [seed, *items]:
            for alias in (("id", key), ("title", titles[key])):
                a, b = root(seed), root(links.setdefault(alias, seed))
                parents[max(a, b)] = min(a, b)
    return {seed: _digest("vf-group|" + root(seed)) for seed in retained}


def _prepare(rows, articles, excluded):
    titles = {key: text._normal(title) for key, title in articles.items()}
    eligible = fetch_relish.select(rows, articles)
    grouped = defaultdict(list)
    for row in rows:
        seed = row["pmid"]
        if not _pid(seed) or _pid(seed) != seed:
            raise ValueError("Noncanonical seed ID")
        grouped[seed].append(row)
    removed = Counter(invalid=0, repeated=0, self_match=0, earlier=0, no_title=0,
                      outside_intersection=0, small_pool=0)
    retained = {}
    too_small = 0
    for seed in sorted(eligible - excluded):
        papers = grouped[seed]
        pools = [_identifiers(row, removed) for row in papers]
        common = set.intersection(*pools)
        removed["outside_intersection"] += len(set.union(*pools) - common)
        ids = []
        for item in common:
            if item == seed:
                removed["self_match"] += 1
            elif item in excluded:
                removed["earlier"] += 1
            elif not titles.get(item):
                removed["no_title"] += 1
            else:
                ids.append(item)
        if len(ids) < MINIMUM:
            too_small += 1
            removed["small_pool"] += len(ids)
            continue
        ordered = sorted(ids, key=lambda item: _digest(f"vf-rel|{seed}|{item}"))
        retained[seed] = (ordered, papers)
    if not retained:
        raise ValueError("No eligible families")
    family = _families(retained, titles)
    sizes = Counter(family.values())
    n_missing = sum(not titles.get(seed) for seed in grouped)
    meta = dict(
        annotations=len(rows), seeds=len(grouped), no_title=n_missing,
        not_protein=len(grouped)-n_missing-len(eligible), screened=len(eligible),
        earlier_seeds=len(eligible & excluded), below_minimum=too_small,
        candidate_removals=dict(removed), minimum=MINIMUM,
        topics=len(retained), families=len(sizes), largest=sorted(sizes.values(), reverse=True)[:10],
        candidates=sum(len(pool) for pool, _ in retained.values()),
        retained_responses=sum(len(rs) for _, rs in retained.values()),
        repeated_seeds=sum(len(rs) > 1 for _, rs in retained.values()),
        pool_sizes={str(k): v for k, v in sorted(Counter(len(p) for p, _ in retained.values()).items())},
        methods=list(METHODS), screen=text.SCREEN.pattern,
        titles_sha256=_digest(json.dumps(titles, sort_keys=True, ensure_ascii=False, separators=(",", ":"))),
    )
    return retained, family, titles, meta


def _ratings(row):
    groups = row["response"]
    if set(groups) != set(CREDIT):
        raise ValueError("Unexpected rating categories")
    marks = {}
    for label, items in groups.items():
        for value in items:
            item = _pid(value)
            if item and marks.setdefault(item, CREDIT[label]) != CREDIT[label]:
                raise ValueError("Conflicting ratings within one response")
    return marks


def _panel(rows, articles, excluded, *, score):
    retained, family, titles, meta = _prepare(rows, articles, excluded)
    if not score:
        return meta
    output = []
    for seed, (pool, responses) in retained.items():
        positions = ranks(titles[seed], [titles[p] for p in pool])
        marks = [_ratings(r) for r in responses]
        items = []
        for pid, rank in zip(pool, zip(*positions, strict=True), strict=True):
            values = [m[pid] for m in marks]
            graded = round(Fraction(sum(values), len(values)))
            strict = round(Fraction(10000 * values.count(10000), len(values)))
            items.append([*rank, graded, strict])
        output.append(dict(topic=_digest("vf-topic|"+seed), family=family[seed],
                           annotators=len(responses), items=items))
    return dict(meta=meta, rows=sorted(output, key=lambda r: r["topic"]))


def _read(path, *, score):
    rows, articles = fetch_relish.metadata(path)
    result = _panel(rows, articles, relish_exclusions.excluded(rows), score=score)
    meta = result["meta"] if score else result
    meta.update(archive_sha256=fetch_relish.CHECKSUM, exclusion_sha256=relish_exclusions.INTERSECTION_SHA256)
    return result


def build(path: Path):
    return _read(path, score=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--inventory", type=Path, help="Inspect ID and metadata flow only.")
    group.add_argument("--open", type=Path, help="Build or verify the independent transfer panel.")
    args = parser.parse_args()
    if args.inventory is not None:
        print(json.dumps(_read(args.inventory, score=False), sort_keys=True))
    else:
        print(text._save(BASE / "transfer.json", build(args.open)))


if __name__ == "__main__":
    main()
