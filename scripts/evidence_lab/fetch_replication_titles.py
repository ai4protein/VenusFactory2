"""Separate 2024 citation cohort. Only --fetch allows metadata requests.

The two years share an index. Removing the known document overlap does not
make this retrospective comparison a prospective study.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from itertools import chain
import json
from pathlib import Path

from scripts.evidence_lab import attribution_corpus as text
from scripts.evidence_lab import fetch_trial_titles as fetch
from scripts.evidence_lab import trial_citations as original


QUERY = fetch.QUERY.replace("2025-", "2024-")
LIMIT = 600
OLD_SOURCE = "3928a05700fbe44c6c11a72a75571a478052c42412d405b78b7c246c9535e22c"
OLD_COHORT = "87bdf28f71b1687c698acbf72bdbc92fade6e29e79a61afd7ce756cfbff3ec5f"


def _blocked(earlier, documents, lists):
    """Use the entire earlier search and every reference, before any filters."""
    ids, names = set(earlier), set()
    for row in chain(documents, chain.from_iterable(lists.values())):
        pid = row["id"].strip()
        if row["source"] == "MED" and pid.isascii() and pid.isdecimal() and int(pid):
            ids.add(int(pid))
        value = text._normal(row["title"])
        if value:
            names.add(value)
    return ids, names


def previous(folder):
    path = folder.parent / "trial-validation"
    if path.resolve() == folder.resolve():
        raise ValueError("Replication must use a distinct directory")
    # The earlier builder checks bibliographic completeness, the order of all
    # 600 reviews, and all historical sources. Never request earlier scores.
    prior = original.build(path, score=False)
    if prior["source_sha256"] != OLD_SOURCE or prior["cohort_sha256"] != OLD_COHORT:
        raise ValueError("Changed 2025 inventory")
    cache = fetch.Bibliography(path, online=False)
    docs = [row for page in cache.reviews() for row in page["items"]]
    cohort = fetch.read(path / "cohort.json")
    if original._digest(cohort) != OLD_COHORT:
        raise ValueError("Changed 2025 review selection")
    citations = {s: cache.references(s) for s in cohort["selected"]}
    if original._digest([docs, citations]) != OLD_SOURCE:
        raise ValueError("Changed 2025 bibliographies")
    return _blocked(fetch.prior(path), docs, citations)


def select(pages, blocked_ids, blocked_titles):
    docs = [row for page in pages for row in page["items"]]
    if len({r["id"] for r in docs}) != len(docs) or any(p["hits"] != len(docs) for p in pages):
        raise ValueError("Search changed during enumeration")
    eligible = {}
    for row in docs:
        pid, name = row["id"], text._normal(row["title"])
        if (row["source"] == "MED" and pid.isascii() and pid.isdecimal()
                and int(pid) > 0 and str(int(pid)) == pid and int(pid) not in blocked_ids
                and name not in blocked_titles and row["hasReferences"] == "Y"
                and row["isOpenAccess"] == "Y" and row["firstPublicationDate"].startswith("2024-")
                and {"protein", "proteins"} & set(name.split())):
            eligible[pid] = name
    unique = {}
    for pid in sorted(eligible, key=lambda p: fetch.sha("vf-replication-seed|" + p)):
        unique.setdefault(eligible[pid], pid)
    if len(unique) < LIMIT:
        raise ValueError(f"Insufficient distinct 2024 review titles ({len(unique)} of {LIMIT})")
    return dict(hits=len(docs), eligible=len(eligible), unique=len(unique), query=QUERY,
                selected=list(unique.values())[:LIMIT])


class Bibliography(fetch.Bibliography):
    """Share the original pagination, cache identity checks and retry log."""

    def page(self, endpoint, params, path):
        if endpoint == "search":
            params = dict(params, query=QUERY)
        return super().page(endpoint, params, path)

    def cohort(self, blocked_ids, blocked_titles):
        pages = self.reviews()
        plan = select(pages, blocked_ids, blocked_titles)
        file = self.root / "cohort.json"
        if self.online and not file.exists():
            fetch.save(file, plan)
        if plan != fetch.read(file):
            raise ValueError("2024 review selection changed")
        return plan, [r for page in pages for r in page["items"]]

    def collect(self):
        if not self.online:
            raise ValueError("Online acquisition requires --fetch")
        exclusions = previous(self.root)
        self.root.mkdir(parents=True, exist_ok=True)
        plan, _ = self.cohort(*exclusions)
        (self.root / "refs").mkdir(exist_ok=True)
        print("Found, eligible, unique, sampled", plan["hits"], plan["eligible"], plan["unique"],
              len(plan["selected"]), flush=True)
        with ThreadPoolExecutor(max_workers=4) as pool:
            for n, _ in enumerate(pool.map(self.references, plan["selected"]), 1):
                if n % 50 == 0:
                    print("Retrieved bibliographies", n, flush=True)


def _prepare(docs, selected, citations, blocked_ids, blocked_titles):
    # Keep all 2024 edges while identifying aliases, so removing a cross-year
    # match cannot turn a repeated article into an apparently unique one.
    aliases = set()
    edges = set()
    for seed, references in citations.items():
        for row in references:
            pid = row["id"]
            if not (row["source"] == "MED" and pid.isascii() and pid.isdecimal()
                    and not pid.startswith("0")):
                continue
            normalized = text._normal(row["title"])
            if normalized:
                edges.add((seed, int(pid)))
                if normalized in blocked_titles and int(pid) not in blocked_ids:
                    aliases.add(int(pid))
    parts = original._prepare(docs, selected, citations, blocked_ids | aliases)
    meta, _, queries, titles, _ = parts
    extra = sum(p in aliases for _, p in edges)
    meta["removed"]["prior"] -= extra
    meta["removed"]["prior_title"] = extra
    meta.update(historical_ids=len(blocked_ids), historical_titles=len(blocked_titles),
                prior_title_ids=len(aliases), prior_source_sha256=OLD_SOURCE,
                prior_cohort_sha256=OLD_COHORT)
    if (any(int(p) in blocked_ids or t in blocked_titles
            for table in (queries, titles) for p, t in table.items())
            or meta["removed"]["prior"] < 0):
        raise ValueError("Historical overlap or inconsistent exclusions")
    return parts


def build(folder: Path, *, score=False):
    """Report closed aggregate coverage by default. Open only on explicit True."""
    if type(score) is not bool:
        raise TypeError("score must be boolean")
    blocked_ids, blocked_titles = previous(folder)
    cache = Bibliography(folder, online=False)
    cohort, docs = cache.cohort(blocked_ids, blocked_titles)
    selected = cohort["selected"]
    citations = {s: cache.references(s) for s in selected}
    meta, groups, queries, titles, owner = _prepare(docs, selected, citations, blocked_ids, blocked_titles)
    meta.update(cohort_sha256=original._digest(cohort), source_sha256=original._digest([docs, citations]))
    if not score:
        return meta
    return dict(meta=meta, rows=original._panel(groups, queries, titles, owner))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("folder", type=Path)
    cli.add_argument("--fetch", action="store_true")
    opts = cli.parse_args()
    if opts.fetch:
        Bibliography(opts.folder, online=True).collect()
    else:
        print(json.dumps(build(opts.folder), sort_keys=True))
