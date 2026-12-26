"""Offline TREC Genomics 2005 title inventory and sealed period rankings."""
from __future__ import annotations

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

from scripts.evidence_lab import attribution_corpus as text
from scripts.evidence_lab import fetch_relish, relish_corpus, relish_exclusions


QRELS = "genomics.qrels.large.txt"
NARRATIVE = "adhoc2005narrative.txt"
HASHES = {
    QRELS: "62479267ad56ecca0f9a37d1c898a16207aa492c0d8b7f74daed6d659a3d2256",
    NARRATIVE: "2887065f9bb3ed86a23c108af8e36df038147f468f7f70d83bb57c0ecfca1a83",
}
TOPICS = tuple(t for t in range(110, 140) if t != 135)
PERIODS = 9
MINIMUM = 20
TITLES_SHA256 = "f43ba27fcc1d4814610f9df6602d9cfa28cd4ce18167e1dcb3249cdbb7e51046"
ASSIGNMENT_SHA256 = "dc43441f7f95af758b07ed430aa0b6b4db3b7dfdedb19fa350e70d908bbecbe7"


def _digest(obj):
    data = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return sha256(data.encode("utf8")).hexdigest()


def _source(root, name):
    data = (root / name).read_bytes()
    if sha256(data).hexdigest() != HASHES[name]:
        raise ValueError(f"Unexpected digest for {name}")
    return data


def _pairs(data):
    # Match only the identifier prefix. Never split, convert or retain the label.
    pairs = set()
    for line in data.splitlines():
        match = re.match(rb"([0-9]{3})\s+0\s+([1-9][0-9]*)\s+", line)
        if not match:
            raise ValueError("Malformed qrels identifier")
        pair = int(match[1]), match[2].decode("ascii")
        if pair in pairs:
            raise ValueError("Duplicate topic and PMID")
        pairs.add(pair)
    return pairs


def _exclude(root, history):
    previous = set().union(*relish_exclusions._previous(history).values())
    seeds, candidates = relish_exclusions._identifiers(fetch_relish.load(root.parent))
    universe = seeds | candidates
    if relish_exclusions._digest(previous) != relish_exclusions.PRIOR_SHA256:
        raise ValueError("Changed historical PMID inventory")
    if relish_exclusions._digest(universe) != relish_exclusions.RELISH_IDS_SHA256:
        raise ValueError("Changed RELISH PMID inventory")
    return previous | universe


def _select(pairs, previous):
    eligible = [(t, p) for t, p in pairs if t in TOPICS]
    outside = {p for t, p in pairs if t not in TOPICS}
    occurrences = Counter(p for _, p in eligible)
    topics = {t: [] for t in TOPICS}
    earlier = shared = 0
    for t, p in sorted(eligible):
        if int(p) in previous:
            earlier += 1
        elif occurrences[p] > 1:
            shared += 1
        else:
            topics[t].append(p)
    meta = dict(all_pairs=len(pairs), eligible_pairs=len(eligible), history_ids=len(previous),
                earlier=earlier, shared=shared, requested=sum(map(len, topics.values())),
                roster_sha256=_digest(topics))
    return topics, outside, meta


def _inventory(root, history):
    pairs = _pairs(_source(root, QRELS))
    if len(pairs) != 39958 or {t for t, _ in pairs} != set(range(100, 150)) - {135}:
        raise ValueError("Unexpected qrels coverage")
    return _select(pairs, _exclude(root, history))


def roster(root: Path, history: Path):
    """Return all pre-cache IDs. Pass their flattened union to one pages() call."""
    return _inventory(root, history)[0]


def _queries(data):
    queries = {}
    for line in data.decode("ascii").splitlines():
        if not line.strip():
            continue
        match = re.fullmatch(r"<([0-9]{3})>(.+)", line)
        if not match:
            raise ValueError("Malformed narrative")
        topic = int(match[1])
        query = text._normal(match[2])
        if topic in queries or not query:
            raise ValueError("Duplicate topic or empty narrative")
        queries[topic] = query
    if set(queries) != set(range(100, 150)):
        raise ValueError("Incomplete narrative file")
    return {t: queries[t] for t in TOPICS}


def _periods(topic, ids):
    def key(salt, pid):
        return sha256(f"{salt}|{topic}|{pid}".encode("ascii")).digest()

    ordered = sorted(ids, key=lambda p: key("vf-period", p))
    return [sorted(ordered[j::PERIODS], key=lambda p: key("vf-withdraw", p))
            for j in range(PERIODS)]


def _prepare(topics, outside, articles, meta):
    # Remove every occurrence of a nonempty repeated title, even when a
    # different topic containing that title would subsequently be too small.
    titles = {pid: text._normal(title) for pid, title in articles.items()}
    counts = Counter(t for t in titles.values() if t)
    retained, sizes = {}, {}
    removed = Counter(shared_outside=0, no_title=0, repeated_title=0, small_pool=0)
    for topic, candidates in sorted(topics.items()):
        ids = []
        for pid in candidates:
            title = titles.get(pid)
            if pid in outside:
                removed["shared_outside"] += 1
            elif not title:
                removed["no_title"] += 1
            elif counts[title] > 1:
                removed["repeated_title"] += 1
            else:
                ids.append(pid)
        pools = _periods(topic, ids)
        sizes[str(topic)] = list(map(len, pools))
        if min(map(len, pools)) < MINIMUM:
            removed["small_pool"] += len(ids)
        else:
            retained[topic] = pools
    n = sum(len(pool) for pools in retained.values() for pool in pools)
    if sum(removed.values()) + n != meta["requested"]:
        raise ValueError("Unbalanced cohort accounting")
    inventory = dict(meta, topics=len(retained), candidates=n, removed=dict(removed),
                     below_minimum=len(topics) - len(retained), periods=PERIODS, minimum=MINIMUM,
                     retained_topics=list(retained), pool_sizes=sizes, methods=list(relish_corpus.METHODS),
                     source_sha256=HASHES.copy(), prior_sha256=relish_exclusions.PRIOR_SHA256,
                     relish_sha256=fetch_relish.CHECKSUM, titles_sha256=_digest(titles),
                     assignment_sha256=_digest(retained))
    return retained, titles, inventory


def _ratings(data, wanted):
    # Only the explicit scoring path can decode the final column.
    marks = {}
    for line in data.splitlines():
        topic, _, pmid, value = line.split()
        key = int(topic), pmid.decode("ascii")
        if key not in wanted:
            continue
        if value not in (b"0", b"1", b"2") or key in marks:
            raise ValueError("Invalid or repeated assessment")
        marks[key] = (5000 * int(value), 10000 * int(value == b"2"))
    if set(marks) != wanted:
        raise ValueError("Missing assessment")
    return marks


def _panel(retained, titles, queries, marks):
    rows = []
    for topic, pools in retained.items():
        ranked = []
        for pool in pools:
            positions = relish_corpus.ranks(queries[topic], [titles[p] for p in pool])
            ranked.append([[*ranks, *marks[topic, p]]
                           for p, ranks in zip(pool, zip(*positions, strict=True), strict=True)])
        rows.append(dict(topic=topic, pools=ranked))
    return rows


def build(root: Path, history: Path, *, score=False):
    """Read cached titles only. Return counts and hashes unless explicitly opened."""
    if type(score) is not bool:
        raise TypeError("score must be a boolean")
    topics, outside, meta = _inventory(root, history)
    queries = _queries(_source(root, NARRATIVE))
    ids = {pid for group in topics.values() for pid in group}
    articles = fetch_relish.pages(root, ids, online=False)
    retained, titles, meta = _prepare(topics, outside, articles, meta)
    if not score:
        return meta
    if not retained:
        raise ValueError("No eligible topics")
    if (meta["titles_sha256"] != TITLES_SHA256 or
            meta["assignment_sha256"] != ASSIGNMENT_SHA256):
        raise ValueError("Cached title inventory or period assignments changed")
    wanted = {(t, p) for t, pools in retained.items() for pool in pools for p in pool}
    marks = _ratings(_source(root, QRELS), wanted)
    return dict(meta=meta, rows=_panel(retained, titles, queries, marks))
