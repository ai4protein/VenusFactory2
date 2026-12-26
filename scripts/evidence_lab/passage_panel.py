"""Offline document retrieval from passage assessment rosters.

Inventory uses only the identifier prefix of each assessment. The explicit
scoring pass collapses the passages of a retained document to one judgment.
"""
from __future__ import annotations

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

from scripts.evidence_lab import mesh_panel as mesh


SOURCES = {
    "train": ("data_2006_trec2006.raw.relevance.tsv.txt", "data_2006_topics_2006topics.txt"),
    "test": ("data_2007_trecgen2007.all.judgments.tsv.txt", "data_2007_2007topics.txt"),
}
HASHES = {
    SOURCES["train"][0]: "0b12dfbfc7d5c5bc2ab6fd8299ad51b76a65bddbd032c5f9e6cd796574bd025a",
    SOURCES["test"][0]: "4a97c55e86a4d85b1692a3584c53a6f264c89c5f0568afb92c8bc887f88269d5",
    SOURCES["train"][1]: "a124a6fcdc0ece430b6a5e5d72ab2a732fa2fde6950a6168102b114db1256c79",
    SOURCES["test"][1]: "b428fe51d9a7d3015c52d38a8b6f13df217c244fab9c6827da85a6b71fc5315e",
}
HISTORY = {
    "exclusions": "e375510f7a7553e0c93f66a526c3481a569d9f57711662ee2efc19a9c4dd976a",
    "identifiers": "e84d82ef2874cca29940a49c6f1f7534efe39d0a95b6b44f8a27c233875ec7f7",
    "records": "8fde43a2de1df2f866a4b982a1c7f36e87ff228cd591ceaad0e281020affddfc",
    "union": "7c66546b48a6ad2c294d1072507d15c6344da2bc2b237812760f6905413f255b",
}
MINIMUM, POOLS, PAGE = 12, 9, 150
_digest = mesh.trial._digest


def _json(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Missing or indirect manifest")
    return json.loads(path.read_bytes(), object_pairs_hook=mesh._unique)


def _history(root):
    prior, titles, digest = mesh._exclusions(root)
    index = _json(root / "identifiers.json")
    manifest = _json(root / "records.json")
    if (digest != HISTORY["exclusions"] or _digest(index) != HISTORY["identifiers"]
            or _digest(manifest) != HISTORY["records"]):
        raise ValueError("Prior inventory digest mismatch")
    if (not isinstance(index, list) or not all(map(mesh._pmid, index))
            or index != sorted(set(index), key=int)):
        raise ValueError("Invalid historical identifiers")
    seen = set()
    for record in mesh._records(root, manifest):
        if record["id"] in seen:
            raise ValueError("Duplicate historical record")
        seen.add(record["id"])
        title = mesh.text._normal(record["title"])
        if title:
            titles.add(title)
    if seen != set(index) or len(seen) != manifest["total"]:
        raise ValueError("Incomplete historical records")
    prior.update(seen)
    if _digest(sorted(prior)) != HISTORY["union"]:
        raise ValueError("Historical union mismatch")
    return prior, titles, dict(ids=len(prior), titles=len(titles), sha256=HISTORY.copy())


def _queries(raw):
    try:
        data = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        data = raw.decode("cp1252")
    topics = {}
    for line in data.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        match = re.fullmatch(r"<([1-9][0-9]*)>(.+)", line)
        if not match:
            raise ValueError("Invalid topic header")
        key, query = int(match[1]), mesh.text._normal(match[2])
        if not query or key in topics:
            raise ValueError("Empty or duplicate topic")
        topics[key] = query
    if not topics:
        raise ValueError("No topics")
    return topics


def _lines(raw):
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith(b"#"):
            continue
        match = re.match(rb"([1-9][0-9]*)\s+([1-9][0-9]*)\s+", line)
        if not match:
            raise ValueError("Invalid assessment identifier prefix")
        yield int(match[1]), match[2].decode("ascii"), line


def _roster(raw, queries, prior, earlier):
    pairs, lines = set(), 0
    for topic, pid, _ in _lines(raw):
        lines += 1
        if topic not in queries:
            raise ValueError("Missing query for assessment")
        pairs.add((topic, pid))
    frequency = Counter(pid for _, pid in pairs)
    roster = {topic: [] for topic in sorted(queries)}
    removed = dict(history=0, previous_year=0, shared=0)
    for topic, pid in sorted(pairs):
        if pid in prior:
            removed["history"] += 1
        elif pid in earlier:
            removed["previous_year"] += 1
        elif frequency[pid] > 1:
            removed["shared"] += 1
        else:
            roster[topic].append(pid)
    info = dict(spans=lines, pairs=len(pairs), distinct_ids=len(frequency), removed=removed,
                requested=sum(map(len, roster.values())), roster_sha256=_digest(roster))
    return roster, set(frequency), info


def _titles(folder, requested):
    ids = sorted(requested, key=int)
    pages = _json(folder / "pages.json")
    names = [f"{i:04d}.json" for i in range((len(ids)+PAGE-1)//PAGE)]
    root = folder / "titles"
    if (not isinstance(pages, dict) or set(pages) != set(names) or root.is_symlink()
            or {p.name for p in root.glob("*.json")} != set(names)):
        raise ValueError("Unexpected title page inventory")
    titles = {}
    for i, name in enumerate(names):
        path = root / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("Invalid title page path")
        raw = path.read_bytes()
        if sha256(raw).hexdigest() != pages[name]:
            raise ValueError("Title page digest mismatch")
        page = json.loads(raw, object_pairs_hook=mesh._unique)
        if (not isinstance(page, dict) or not page.keys() <= set(ids[i*PAGE:(i+1)*PAGE])
                or any(type(v) is not str for v in page.values())):
            raise ValueError("Incorrect title page membership or schema")
        titles.update((pid, mesh.text._normal(value)) for pid, value in page.items())
    return titles, _digest(pages)


def _assign(roster, titles, prior_titles, frequency, info):
    groups, sizes = {}, {}
    removed = info["removed"]
    removed.update(missing=0, prior_title=0, alias=0, small_pool=0)
    for topic, ids in roster.items():
        eligible = []
        for pid in ids:
            title = titles.get(pid)
            if not title:
                removed["missing"] += 1
            elif title in prior_titles:
                removed["prior_title"] += 1
            elif frequency[title] > 1:
                removed["alias"] += 1
            else:
                eligible.append(pid)
        order = mesh._ordered(eligible, "vf-span-pool")
        pools = [mesh._ordered(order[j::POOLS], "vf-span-tie") for j in range(POOLS)]
        sizes[str(topic)] = list(map(len, pools))
        if min(sizes[str(topic)]) < MINIMUM:
            removed["small_pool"] += len(eligible)
        else:
            groups[topic] = pools
    total = sum(len(p) for pools in groups.values() for p in pools)
    if total + sum(removed.values()) != info["pairs"]:
        raise ValueError("Unbalanced document accounting")
    info.update(topics=len(groups), retained_topics=list(groups), pool_sizes=sizes,
                candidates=total, below_minimum=len(roster)-len(groups))
    return groups


def _relevance(raw, split, groups):
    wanted = {(t, pid) for t, pools in groups.items() for pool in pools for pid in pool}
    size, positive = ((6, {b"DEFINITELY", b"POSSIBLY"}) if split == "train"
                      else (5, {b"RELEVANT"}))
    seen, hits = set(), set()
    for topic, pid, line in _lines(raw):
        key = topic, pid
        if key not in wanted:
            continue
        parts = line.split(None, size-1)
        if len(parts) != size:
            raise ValueError("Missing assessment field")
        seen.add(key)
        if parts[-1] in positive:
            hits.add(pid)
    if seen != wanted:
        raise ValueError("Missing retained assessment")
    return hits


def _scores(query, pool, titles, hits):
    # As in mesh._top_ten, document order resolves component and fusion ties.
    ranks = mesh.relish_corpus.ranks(query, [titles[pid] for pid in pool])
    basis = [tuple(10**9 // (60+r) for r in row) for row in zip(*ranks, strict=True)]
    if len(basis) != len(pool) or len(pool) < MINIMUM:
        raise ValueError("Invalid ranking dimensions")
    scores = []
    for weights in mesh.trial.WEIGHTS:
        totals = [sum(w*x for w, x in zip(weights, row, strict=True)) for row in basis]
        top = sorted(range(len(pool)), key=totals.__getitem__, reverse=True)[:10]
        scores.append(1000 * sum(pool[i] in hits for i in top))
    return scores


def build(folder: Path, *, score=False):
    """Read a pinned offline cache. Return only inventory unless explicitly scored."""
    if type(score) is not bool:
        raise TypeError("score must be boolean")
    raw = {}
    for name, expected in HASHES.items():
        path = folder / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("Missing or indirect source")
        raw[name] = path.read_bytes()
        if sha256(raw[name]).hexdigest() != expected:
            raise ValueError("Source digest mismatch")
    prior, names, history = _history(folder.parent / "expert-validation")
    meta = dict(history=history, source_sha256=HASHES.copy(), minimum=MINIMUM, pools=POOLS,
                methods=list(mesh.relish_corpus.METHODS), weights=[w[:] for w in mesh.trial.WEIGHTS])
    earlier, requested = set(), set()
    queries, rosters, groups = {}, {}, {}
    for split, (source, topics) in SOURCES.items():
        queries[split] = _queries(raw[topics])
        roster, earlier, meta[split] = _roster(raw[source], queries[split], prior, earlier)
        rosters[split] = roster
        requested.update(pid for ids in roster.values() for pid in ids)
    titles, pages_digest = _titles(folder, requested)
    frequency = Counter(t for t in titles.values() if t)
    for split, roster in rosters.items():
        groups[split] = _assign(roster, titles, names, frequency, meta[split])
    meta.update(pages_sha256=pages_digest, titles_sha256=_digest(titles),
                assignment_sha256=_digest(groups))
    if not score:
        return meta
    out = dict(meta=meta)
    for split, (source, _) in SOURCES.items():
        if not groups[split]:
            raise ValueError("No retained topics in "+split)
        hits = _relevance(raw[source], split, groups[split])
        out[split] = [dict(topic=t, pools=[_scores(queries[split][t], pool, titles, hits)
                                          for pool in pools])
                      for t, pools in groups[split].items()]
    return out
