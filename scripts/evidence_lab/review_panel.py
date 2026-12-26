"""Build blinded, numerical evaluation panels from local bibliographic caches."""
from __future__ import annotations

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from scripts.evidence_lab import mesh_panel as mesh, passage_panel as passage
from scripts.evidence_lab import review_archive as archive

digest = mesh.trial._digest
REFERENCE = 1200
WIDTH = mesh.POOLS * mesh.SIZE


def curation(records):
    ids = [pid for pid, _, _ in records]
    titles = {pid: title for pid, title, _ in records}
    labels = {pid: label for pid, _, label in records}
    if (len(ids) != len(titles) or len(set(titles.values())) != len(ids)
            or any(type(v) is not int or v not in (0, 1) for v in labels.values())
            or any(not t or t != mesh.text._normal(t) for t in titles.values())
            or ids != mesh._ordered(ids, "vf-review-triage-order")):
        raise ValueError("Unbalanced or unsorted curation records")
    seeds = [pid for pid in ids[:REFERENCE] if labels[pid]][:mesh.QUERIES]
    held = ids[REFERENCE:]
    if len(seeds) != mesh.QUERIES or len(held) < 2*WIDTH:
        raise ValueError("Incomplete reference or test")
    groups, rows = [], []
    for start in range(0, len(held)-WIDTH+1, WIDTH):
        pools = [held[i:i+mesh.SIZE] for i in range(start, start+WIDTH, mesh.SIZE)]
        groups.append(pools)
        reviews = []
        for seed in seeds:
            queries = [[1000*sum(labels[pid] for pid in hit)
                        for hit in mesh._top_ten(titles[seed], pool, titles)] for pool in pools]
            reviews.append(queries)
        rows.append(dict(topic=len(rows)+1, reviews=reviews))
    used = held[:len(groups)*WIDTH]
    info = dict(reference=REFERENCE, shared_queries=len(seeds), groups=len(groups), candidates=len(used),
                positives=sum(labels[pid] for pid in used), remainder=len(held)-len(used),
                assignment=digest([seeds, groups]), records=digest(records))
    return dict(meta=info, rows=rows)


def index(folder, blocked, aliases):
    manifest = passage._json(folder/"records.json")
    ids = passage._json(folder/"identifiers.json")
    seen, names, eligible = set(), Counter(), {}
    removed = Counter(nonmanual=0, year=0, keyword=0, prior_id=0, prior_title=0, alias=0, remainder=0)
    for item in mesh._records(folder, manifest):
        pid = item["id"]
        if pid in seen:
            raise ValueError("Repeated PMID")
        seen.add(pid)
        title = mesh.text._normal(item["title"])
        names[title] += 1
        if item["method"] != "Manual":
            removed["nonmanual"] += 1
        elif item["completed"] not in (2009, 2010, 2011):
            removed["year"] += 1
        elif {"protein", "proteins"}.isdisjoint(title.split()):
            removed["keyword"] += 1
        elif pid in blocked:
            removed["prior_id"] += 1
        elif title in aliases:
            removed["prior_title"] += 1
        else:
            eligible[pid] = title
    if len(seen) != manifest["total"] or ids != sorted(seen, key=int):
        raise ValueError("Inconsistent indexing roster")
    unique = {pid: title for pid, title in eligible.items() if names[title] == 1}
    removed["alias"] = len(eligible)-len(unique)
    removed["remainder"] = len(unique) % mesh.BLOCK
    groups = mesh._groups(unique)
    queries = {p: unique[p] for seeds, _ in groups for p in seeds}
    titles = {p: unique[p] for _, pools in groups for pool in pools for p in pool}
    used = queries.keys() | titles.keys()
    if (len(used) != len(groups)*mesh.BLOCK or len(used)+removed.total() != len(seen)
            or used & blocked or aliases.intersection(unique.values()) or len(groups) < 2):
        raise ValueError("Overlap or incomplete assignment")
    labels = mesh._labels(folder, manifest, used)
    broad, _ = mesh._panel(groups, queries, titles, labels)
    info = dict(records=len(seen), groups=len(groups), queries=len(queries), candidates=len(titles),
                removed=dict(removed), blocked=len(blocked), aliases=len(aliases),
                exclusions=digest([sorted(blocked), sorted(aliases)]), source=digest(manifest),
                assignment=digest(groups), titles=digest([queries, titles]))
    return dict(meta=info, rows=broad)


def verify_index_receipts(folder, manifest):
    """Link every projected page and all five searches to their acquisition log."""
    logs = [json.loads(line, object_pairs_hook=mesh._unique)
            for line in (folder/"metadata.jsonl").read_bytes().splitlines()]
    for key in ("esearch", "efetch"):
        actual = [row["projected"] for row in logs if row["endpoint"] == key and "error" not in row]
        if key == "efetch":
            expected = [manifest["pages"][k] for k in sorted(manifest["pages"])]
        else:
            files = [folder/name for name in ("2009-01.json", "2009-04.json", "2009-07.json",
                                              "2009-10.json", "2009.json")]
            expected = [sha256(f.read_bytes()).hexdigest() for f in files]
        if actual != expected:
            raise ValueError("Index projection disagrees with transport receipts")


def build(folder: Path):
    verify_index_receipts(folder/"index09", passage._json(folder/"index09"/"records.json"))
    ordered, source = archive.prepare(folder)
    ids, titles = archive.historical(folder)
    all_titles = archive.all_titles(folder)
    if (len(all_titles) != 12604 or any(pid in ids or title in titles or all_titles.get(pid) != title
                                      for pid, title, _ in ordered)):
        raise ValueError("Missing source or overlap with development")
    expert = curation(ordered)
    info = index(folder/"index09", ids | set(all_titles), titles | {t for t in all_titles.values() if t})
    return dict(source=source, expert=expert, index09=info)
