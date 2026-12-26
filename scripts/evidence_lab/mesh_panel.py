"""Offline, title-only retrieval with two definitions of shared indexing."""
from __future__ import annotations

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

from scripts.evidence_lab import attribution_corpus as text
from scripts.evidence_lab import relish_corpus, trial_citations as trial


QUERIES, POOLS, SIZE = 6, 9, 22
BLOCK = QUERIES + POOLS * SIZE
FIELDS = {"id", "title", "method", "completed", "descriptors", "qualified"}


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON field")
    return result


def _pmid(value):
    return type(value) is str and re.fullmatch(r"[1-9][0-9]*", value)


def _exclusions(folder):
    data = json.loads((folder / "exclusions.json").read_bytes(), object_pairs_hook=_unique)
    if not isinstance(data, dict) or set(data) != {"ids", "titles"}:
        raise ValueError("Invalid exclusions")
    ids, titles = data["ids"], data["titles"]
    if (not isinstance(ids, list) or not isinstance(titles, list)
            or not all(map(_pmid, ids))
            or any(type(t) is not str or not t or text._normal(t) != t for t in titles)
            or ids != sorted(set(ids)) or titles != sorted(set(titles))):
        raise ValueError("Expect sorted, unique, normalized exclusions")
    return set(ids), set(titles), trial._digest(data)


def _records(folder, manifest):
    """Check the same pinned bytes on the inventory and explicit scoring passes."""
    if (not isinstance(manifest, dict) or set(manifest) != {"pages", "total"}
            or type(manifest["total"]) is not int or manifest["total"] < 1
            or not isinstance(manifest["pages"], dict) or not manifest["pages"]):
        raise ValueError("Invalid record manifest")
    pages = manifest["pages"]
    directory = folder / "records"
    names = [f"{i:04d}.json" for i in range(len(pages))]
    if set(pages) != set(names) or {p.name for p in directory.glob("*.json")} != set(names):
        raise ValueError("Unexpected record page inventory")
    for name in names:
        path = directory / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("Invalid page path")
        raw = path.read_bytes()
        if sha256(raw).hexdigest() != pages[name]:
            raise ValueError("Record page digest mismatch")
        page = json.loads(raw, object_pairs_hook=_unique)
        if not isinstance(page, list) or not page:
            raise ValueError("Empty or malformed record page")
        for item in page:
            if (not isinstance(item, dict) or set(item) != FIELDS or not _pmid(item["id"])
                    or type(item["title"]) is not str or type(item["method"]) is not str
                    or type(item["completed"]) is not int):
                raise ValueError("Malformed record")
            yield item


def _ordered(ids, salt):
    return sorted(ids, key=lambda pid: sha256((salt + "|" + pid).encode("ascii")).digest())


def _groups(eligible):
    order = _ordered(eligible, "vf-index")
    groups = []
    for start in range(0, len(order) - BLOCK + 1, BLOCK):
        block = order[start:start+BLOCK]
        candidates = _ordered(block[QUERIES:], "vf-index-pool")
        pools = [_ordered(candidates[i::POOLS], "vf-index-tie") for i in range(POOLS)]
        groups.append((block[:QUERIES], pools))
    return groups


def _inventory(folder, manifest):
    prior_ids, prior_titles, exclusions_hash = _exclusions(folder)
    seen, aliases, eligible = set(), Counter(), {}
    removed = Counter(nonmanual=0, year=0, keyword=0, prior_id=0, prior_title=0,
                      alias=0, remainder=0)
    for item in _records(folder, manifest):
        pid = item["id"]
        if pid in seen:
            raise ValueError("Duplicate record identifier")
        seen.add(pid)
        title = text._normal(item["title"])
        # Count collisions even with records that fail another inclusion test.
        aliases[title] += 1
        if item["method"] != "Manual":
            removed["nonmanual"] += 1
        elif item["completed"] not in (2008, 2009, 2010):
            removed["year"] += 1
        elif {"protein", "proteins"}.isdisjoint(title.split()):
            removed["keyword"] += 1
        elif pid in prior_ids:
            removed["prior_id"] += 1
        elif title in prior_titles:
            removed["prior_title"] += 1
        else:
            eligible[pid] = title
    if len(seen) != manifest["total"]:
        raise ValueError("Record total mismatch")
    unique = {pid: t for pid, t in eligible.items() if aliases[t] == 1}
    removed["alias"] = len(eligible) - len(unique)
    removed["remainder"] = len(unique) % BLOCK
    groups = _groups(unique)
    queries = {p: unique[p] for seeds, _ in groups for p in seeds}
    titles = {p: unique[p] for _, pools in groups for pool in pools for p in pool}
    sizes = [list(map(len, pools)) for _, pools in groups]
    if (queries.keys() & titles.keys() or len(queries) != QUERIES * len(groups)
            or len(titles) != POOLS * SIZE * len(groups)
            or sizes != [[SIZE] * POOLS] * len(groups)
            or len(queries) + len(titles) + sum(removed.values()) != len(seen)):
        raise ValueError("Unbalanced record assignment")
    meta = dict(records=len(seen), historical_ids=len(prior_ids), historical_titles=len(prior_titles),
                removed=dict(removed), eligible=len(unique), reviews=len(queries), topics=len(groups),
                candidates=len(titles), pool_sizes=sizes, methods=list(relish_corpus.METHODS),
                weights=[w[:] for w in trial.WEIGHTS], titles_sha256=trial._digest([queries, titles]),
                assignment_sha256=trial._digest(groups), source_sha256=trial._digest(manifest),
                exclusions_sha256=exclusions_hash)
    return meta, groups, queries, titles


def _labels(folder, manifest, retained):
    labels = {}
    for item in _records(folder, manifest):
        pid = item["id"]
        if pid not in retained:
            continue
        for field in ("descriptors", "qualified"):
            values = item[field]
            if (not isinstance(values, list)
                    or any(type(k) is not str or not k or k.strip() != k for k in values)):
                raise ValueError("Invalid index identifiers")
        strict = set(item["descriptors"])
        labels[pid] = (strict.union(item["qualified"]), strict)
    if labels.keys() != retained:
        raise ValueError("Incomplete index identifiers")
    return labels


def _top_ten(query, pool, titles):
    """Match trial._scores, sharing the same rankings across both endpoints."""
    ranks = relish_corpus.ranks(query, [titles[p] for p in pool])
    basis = [tuple(10**9 // (60 + x) for x in values) for values in zip(*ranks, strict=True)]
    if len(basis) != SIZE or len(pool) != SIZE:
        raise ValueError("Invalid ranking dimensions")
    for a, b, c, d, e in trial.WEIGHTS:
        combined = [a*x + b*y + c*z + d*u + e*v for x, y, z, u, v in basis]
        top = sorted(range(SIZE), key=combined.__getitem__, reverse=True)[:10]
        yield [pool[i] for i in top]


def _panel(groups, queries, titles, labels):
    rows, strict = [], []
    for topic, (seeds, pools) in enumerate(groups, 1):
        primary, sensitivity = [], []
        for seed in seeds:
            both, narrow = [], []
            for pool in pools:
                hits, direct = [], []
                for top in _top_ten(queries[seed], pool, titles):
                    hits.append(1000 * sum(not labels[seed][0].isdisjoint(labels[p][0]) for p in top))
                    direct.append(1000 * sum(not labels[seed][1].isdisjoint(labels[p][1]) for p in top))
                both.append(hits)
                narrow.append(direct)
            primary.append(both)
            sensitivity.append(narrow)
        rows.append(dict(topic=topic, reviews=primary))
        strict.append(dict(topic=topic, reviews=sensitivity))
    return rows, strict


def build(folder: Path, score=False):
    """Return aggregate inventory. Only explicit True accesses index labels."""
    if type(score) is not bool:
        raise TypeError("score must be boolean")
    manifest = json.loads((folder / "records.json").read_bytes(), object_pairs_hook=_unique)
    meta, groups, queries, titles = _inventory(folder, manifest)
    if not score:
        return meta
    if not groups:
        raise ValueError("No complete index groups")
    labels = _labels(folder, manifest, queries.keys() | titles.keys())
    rows, strict = _panel(groups, queries, titles, labels)
    return dict(meta=meta, rows=rows, strict=strict)
