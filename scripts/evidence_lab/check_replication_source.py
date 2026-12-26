"""Reconstruct the 2024 replication after release, without importing either producer."""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path
from urllib.parse import urlencode

from scripts.evidence_lab import check_trial_source as trial


BASE = trial.ROOT / "docs/rsi/generator-inheritance"
QUERY = ('SRC:MED AND PUB_TYPE:"Review" AND (TITLE:protein OR TITLE:proteins) '
         'AND FIRST_PDATE:[2024-01-01 TO 2024-12-31] AND OPEN_ACCESS:Y')
require = trial.require
normalize = trial.bio.normalize_text
read = trial.audit.read


def _keys(records):
    identifiers, titles = set(), set()
    for item in records:
        if item["source"] == "MED":
            key = trial.audit._canonical(item["id"].strip())
            if key:
                identifiers.add(key)
        title = normalize(item["title"])
        if title:
            titles.add(title)
    return identifiers, titles


def inventory(docs, refs):
    """Include all search hits and every reference, even from incomplete groups."""
    return {"search": _keys(docs),
            "citations": _keys(row for articles in refs.values() for row in articles)}


def overlap(earlier, current):
    """Count distinct identifiers and normalized titles separately for all four pairings."""
    return {f"{x}_2025_vs_{y}_2024": dict(pmids=len(a & b), titles=len(t & u))
            for x, (a, t) in earlier.items() for y, (b, u) in current.items()}


def previous(folder):
    old = folder.parent / "trial-validation"
    require(old.resolve() != folder.resolve(), "Separate year directories required")
    history = trial.exclusions(old)
    docs = trial.records(old)
    plan = trial.selection(docs, history)
    require(trial.audit.equals(plan, read(old/"cohort.json")), "Earlier review selection changed")
    refs = {key: trial.records(old, key) for key in plan["selected"]}
    require(trial.fingerprint([docs, refs]) == trial.CACHE, "Changed 2025 source")
    return history, inventory(docs, refs), trial.fingerprint(plan)


def reviews(folder):
    """The 2024 search has its own URL. Bibliography endpoints are unchanged."""
    cursor, hits, docs = "*", None, []
    visited = set()
    for index in range(20):
        require(type(cursor) is str and cursor and cursor not in visited, "Invalid search cursor")
        visited.add(cursor)
        params = urlencode([("query", QUERY), ("cursorMark", cursor), ("resultType", "lite"),
                            ("format", "json"), ("pageSize", 1000)])
        page = read(folder/f"search-{index}.json")
        require(page["url"] == trial.audit.digest(trial.SERVICE + "search?" + params),
                "Wrong search cache identity")
        hits = page["hits"] if hits is None else hits
        require(type(page["hits"]) is int and hits == page["hits"] and
                type(page["items"]) is list and len(page["items"]) <= 1000, "Search page count changed")
        docs.extend(page["items"])
        if len(docs) == hits:
            return docs
        require(len(docs) < hits and page["items"], "Incomplete search")
        cursor = page["cursor"]
    raise ValueError("Search page limit exceeded")


def exclusions(history, prior):
    previous_ids = history.union(*(ids for ids, _ in prior.values()))
    previous_titles = set().union(*(titles for _, titles in prior.values()))
    return previous_ids, previous_titles


def select(docs, omit, titles, limit=600):
    require(len({item["id"] for item in docs}) == len(docs), "Repeated search identifier")
    by_name = defaultdict(list)
    for item in docs:
        identifier = item["id"]
        name = normalize(item["title"])
        if (identifier != trial.audit._canonical(identifier) or identifier in omit or name in titles
                or item["source"] != "MED" or item["firstPublicationDate"][:5] != "2024-"
                or (item["isOpenAccess"], item["hasReferences"]) != ("Y", "Y")
                or not set(name.split()).intersection(("protein", "proteins"))):
            continue
        by_name[name].append((trial.audit.digest("vf-replication-seed|" + identifier), identifier))
    ordered = sorted(min(values) for values in by_name.values())
    require(len(ordered) >= limit, "Too few distinct review titles")
    return dict(hits=len(docs), eligible=sum(map(len, by_name.values())), unique=len(ordered),
                query=QUERY, selected=[k for _, k in ordered[:limit]])


def _aliases(refs, omit, forbidden):
    # One cross-year title match removes every named edge of that PMID. Keep
    # the multiplicity by citing review, independently of raw reference order.
    reviewers, names = defaultdict(set), defaultdict(set)
    for seed, rows in refs.items():
        for item in rows:
            p = item["id"]
            if item["source"] != "MED" or p != trial.audit._canonical(p) or p in omit:
                continue
            name = normalize(item["title"])
            if name:
                reviewers[p].add(seed)
                names[p].add(name)
    extra = {pid for pid, values in names.items() if values & forbidden}
    return extra, sum(len(reviewers[p]) for p in extra)


def regroup(docs, plan, refs, history, prior, cohort_digest):
    omit, forbidden = exclusions(history, prior)
    selected = set(plan["selected"])
    for doc in docs:
        if doc["id"] in selected:
            require(doc["id"] not in omit and normalize(doc["title"]) not in forbidden,
                    "Prior review or reference used as a query")
    raw_overlaps = overlap(prior, inventory(docs, refs))
    extra, edges = _aliases(refs, omit, forbidden)
    parts = trial.regroup(docs, plan, refs, omit | extra)
    stats, _, queries, papers, _ = parts
    stats["removed"]["prior"] -= edges
    stats["removed"]["prior_title"] = edges
    stats.update(historical_ids=len(omit), historical_titles=len(forbidden), prior_title_ids=len(extra),
                 prior_source_sha256=trial.CACHE, prior_cohort_sha256=cohort_digest)
    require(stats["removed"]["prior"] >= 0 and
            stats["candidates"] + sum(stats["removed"].values()) == stats["references"],
            "Unbalanced cross-year exclusions")
    kept = {"search": (set(queries), set(queries.values())),
            "citations": (set(papers), set(papers.values()))}
    surviving = overlap(prior, kept)
    require(not any(sum(counts.values()) for counts in surviving.values()),
            "Retained cross-year identifier or title overlap")
    require((set(queries) | set(papers)).isdisjoint(history | extra),
            "Retained prior identifier or alternate title")
    return parts, dict(before=raw_overlaps, after=surviving)


def verify(folder, base=BASE):
    saved = read(base/"panel.json")
    frozen = read(base/"inventory.json")
    require(trial.audit.equals(saved["meta"], frozen), "Panel disagrees with sealed inventory")
    history, prior, cohort_digest = previous(folder)
    docs = reviews(folder)
    plan = select(docs, *exclusions(history, prior))
    require(trial.audit.equals(plan, read(folder/"cohort.json")), "Changed 2024 review selection")
    refs = {seed: trial.records(folder, seed) for seed in plan["selected"]}
    parts, counts = regroup(docs, plan, refs, history, prior, cohort_digest)
    # The checked-in inventory commits to the release. No 2024 source hash,
    # sample count or observed score is built into the verifier.
    require(trial.audit.equals(parts[0], frozen), "Reconstructed inventory differs")
    return dict(**trial.compare(parts, saved), cross_year=counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--base", type=Path, default=BASE)
    options = parser.parse_args()
    print(json.dumps(verify(options.folder, options.base), sort_keys=True))
