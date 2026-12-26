"""Offline inventory and top-ten citation recovery from cached review bibliographies."""
from __future__ import annotations

from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re

from scripts.evidence_lab import attribution_corpus as text
from scripts.evidence_lab import fetch_trial_titles as fetch
from scripts.evidence_lab import memory_panel, relish_corpus


MINIMUM = 30
GROUP = 6
POOLS = 9
ANCHOR = [0, 1, 0, 0, 0]
WEIGHTS = [ANCHOR, *(w for w in memory_panel.dm.BANK if w != ANCHOR)]


def _digest(value):
    packed = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return sha256(packed.encode("utf8")).hexdigest()


def _partition(ids):
    order = sorted(ids, key=lambda p: fetch.sha("vf-trial-pool|" + p))
    pools = [sorted(order[j::POOLS], key=lambda p: fetch.sha("vf-trial-tie|" + p))
             for j in range(POOLS)]
    if min(map(len, pools)) < 20:
        raise ValueError("Insufficient documents for nine pools")
    return pools


def _collect(selected, references):
    # Resolve ambiguities against every sampled bibliography before censoring
    # any reviews. Even a missing title can establish cross-review PMID reuse.
    owners, names, aliases = defaultdict(set), defaultdict(set), defaultdict(set)
    removed = Counter(noncanonical=0, no_title=0, repeated=0, prior=0, review_id=0,
                      inconsistent=0, shared=0, alias=0, review_title=0,
                      too_small=0, remainder=0)
    total = 0
    candidates = {}
    for seed in selected:
        available = set()
        for row in references[seed]:
            total += 1
            pid = row["id"]
            if row["source"] != "MED" or type(pid) is not str or not re.fullmatch(r"[1-9][0-9]*", pid):
                removed["noncanonical"] += 1
                continue
            owners[pid].add(seed)
            title = text._normal(row["title"])
            if not title:
                removed["no_title"] += 1
                continue
            names[pid].add(title)
            aliases[title].add(pid)
            if pid in available:
                removed["repeated"] += 1
            available.add(pid)
        candidates[seed] = available
    return total, candidates, owners, names, aliases, removed


def _prepare(docs, selected, references, earlier):
    queries = {r["id"]: text._normal(r["title"]) for r in docs}
    query_ids = {int(p) for p in queries if p.isascii() and p.isdecimal()}
    query_titles = set(queries.values())
    if (len(queries) != len(docs) or len(set(selected)) != len(selected)
            or set(references) != set(selected) or any(not queries.get(s) for s in selected)
            or len({queries[s] for s in selected}) != len(selected)):
        raise ValueError("Invalid or incomplete review inventory")
    total, candidates, owners, names, aliases, removed = _collect(selected, references)
    titles, owner, eligible = {}, {}, []
    for seed in selected:
        usable = []
        for pid in candidates[seed]:
            if int(pid) in earlier:
                removed["prior"] += 1
            elif int(pid) in query_ids:
                removed["review_id"] += 1
            elif len(names[pid]) != 1:
                removed["inconsistent"] += 1
            elif len(owners[pid]) != 1:
                removed["shared"] += 1
            else:
                title = next(iter(names[pid]))
                if len(aliases[title]) != 1:
                    removed["alias"] += 1
                elif title in query_titles:
                    removed["review_title"] += 1
                else:
                    titles[pid], owner[pid] = title, seed
                    usable.append(pid)
        if len(usable) < MINIMUM:
            removed["too_small"] += len(usable)
        else:
            eligible.append((seed, usable))

    used = len(eligible) // GROUP * GROUP
    removed["remainder"] = sum(len(ids) for _, ids in eligible[used:])
    groups = []
    for index in range(0, used, GROUP):
        members = eligible[index:index+GROUP]
        pools = _partition(pid for _, ids in members for pid in ids)
        groups.append(([s for s, _ in members], pools))
    sizes = [list(map(len, pools)) for _, pools in groups]
    count = sum(map(sum, sizes))
    retained = {pid for _, pools in groups for pool in pools for pid in pool}
    if count != len(retained) or count + sum(removed.values()) != total:
        raise ValueError("Unbalanced reference exclusions")
    titles = {p: titles[p] for p in retained}
    owner = {p: owner[p] for p in retained}
    queries = {s: queries[s] for seeds, _ in groups for s in seeds}
    meta = dict(search_hits=len(docs), selected=len(selected), historical_ids=len(earlier),
                references=total, removed=dict(removed), minimum=MINIMUM, eligible=len(eligible),
                below_minimum=len(selected)-len(eligible), remainder=len(eligible)-used,
                reviews=used, topics=len(groups), candidates=count, pool_sizes=sizes,
                methods=list(relish_corpus.METHODS), weights=[w[:] for w in WEIGHTS],
                titles_sha256=_digest([queries, titles]), assignment_sha256=_digest([groups, owner]))
    return meta, groups, queries, titles, owner


def _scores(query, seed, pool, titles, owner):
    # Input order breaks component rank ties and the final integer score ties.
    ranks = relish_corpus.ranks(query, [titles[p] for p in pool])
    basis = [tuple(10**9 // (60 + x) for x in values) for values in zip(*ranks, strict=True)]
    if len(basis) != len(pool) or len(pool) < 20:
        raise ValueError("Invalid ranking dimensions")
    scores = []
    for a, b, c, d, e in WEIGHTS:
        combined = [a*x + b*y + c*z + d*u + e*v for x, y, z, u, v in basis]
        top = sorted(range(len(pool)), key=combined.__getitem__, reverse=True)[:10]
        scores.append(1000 * sum(owner[pool[i]] == seed for i in top))
    return scores


def _panel(groups, queries, titles, owner):
    if not groups:
        raise ValueError("No complete six-review groups")
    rows = []
    for topic, (seeds, pools) in enumerate(groups, 1):
        reviews = [[_scores(queries[s], s, pool, titles, owner) for pool in pools] for s in seeds]
        rows.append(dict(topic=topic, reviews=reviews))
    return rows


def build(folder: Path, *, score=False):
    """Use the complete local cache. Only an explicit True opens citation scoring."""
    if type(score) is not bool:
        raise TypeError("score must be boolean")
    cache = fetch.Bibliography(folder, online=False)
    pages = cache.reviews()
    earlier = fetch.prior(folder)
    cohort = fetch.read(folder / "cohort.json")
    if cohort != fetch.select(pages, earlier):
        raise ValueError("Frozen review cohort changed")
    selected = cohort["selected"]
    docs = [r for page in pages for r in page["items"]]
    references = {seed: cache.references(seed) for seed in selected}
    meta, groups, queries, titles, owner = _prepare(docs, selected, references, earlier)
    meta.update(cohort_sha256=_digest(cohort), source_sha256=_digest([docs, references]))
    if not score:
        return meta
    return dict(meta=meta, rows=_panel(groups, queries, titles, owner))
