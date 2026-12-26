"""Reconstruct the manual-index panel from locally projected bibliographic fields.

No providers, collection scripts or production rankings are imported. This
checks consistency with the projected pages and the supplied historical
exclusion snapshot, not the acquisition or expert indexing of the documents.
"""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from . import check_trial_source as prior


ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT/"docs/rsi/index-transfer"
require = prior.require
normalize = prior.bio.normalize_text
fingerprint = prior.fingerprint
FIELDS = {"id", "title", "method", "completed", "descriptors", "qualified"}


def raw(path):
    require(path.is_file() and not path.is_symlink() and path.absolute() == path.resolve(),
            "Missing or indirect file "+path.name)
    return path.read_bytes()


def unique(items):
    value = dict(items)
    require(len(value) == len(items), "Duplicate JSON key")
    return value


def read(path):
    return json.loads(raw(path), object_pairs_hook=unique)


def identifier(value):
    return type(value) is str and value.isascii() and value.isdecimal() and not value.startswith("0")


def records(folder):
    info = read(folder/"records.json")
    require(type(info) is dict and set(info) == {"pages", "total"} and type(info["total"]) is int
            and info["total"] > 0 and type(info["pages"]) is dict and info["pages"], "Page manifest")
    pages = info["pages"]
    directory = folder/"records"
    names = [f"{i:04d}.json" for i in range(len(pages))]
    require(directory.is_dir() and not directory.is_symlink()
            and set(names) == set(pages) == {p.name for p in directory.glob("*.json")}, "Page coverage")
    documents = {}
    for name in names:
        content = raw(directory/name)
        require(sha256(content).hexdigest() == pages[name], "Page hash "+name)
        rows = json.loads(content, object_pairs_hook=unique)
        require(type(rows) is list and rows, "Empty record page")
        for row in rows:
            require(type(row) is dict and set(row) == FIELDS and identifier(row["id"]), "Record fields")
            require(row["id"] not in documents, "Duplicate PMID")
            require(type(row["title"]) is str and type(row["method"]) is str
                    and type(row["completed"]) is int, "Invalid title or provenance")
            documents[row["id"]] = row
    require(len(documents) == info["total"], "PMID count")
    return info, documents


def exclusions(folder):
    values = read(folder/"exclusions.json")
    require(type(values) is dict and set(values) == {"ids", "titles"}, "Exclusion fields")
    ids, titles = values["ids"], values["titles"]
    require(type(ids) is list and all(map(identifier, ids)) and ids == sorted(set(ids)), "Excluded identifiers")
    require(type(titles) is list and all(type(v) is str and v and normalize(v) == v for v in titles)
            and titles == sorted(set(titles)), "Excluded titles")
    return values


def assignment(manifest, documents, omitted):
    """Use only identifiers, provenance and titles. Count aliases in the entire input."""
    titles = {key: normalize(row["title"]) for key, row in documents.items()}
    aliases = Counter(titles.values())
    ids, old = set(omitted["ids"]), set(omitted["titles"])
    removed = dict.fromkeys(("nonmanual", "year", "keyword", "prior_id", "prior_title", "alias"), 0)
    retained = []
    for key, row in documents.items():
        title = titles[key]
        if row["method"] != "Manual":
            reason = "nonmanual"
        elif row["completed"] not in (2008, 2009, 2010):
            reason = "year"
        elif not {"protein", "proteins"}.intersection(title.split()):
            reason = "keyword"
        elif key in ids:
            reason = "prior_id"
        elif title in old:
            reason = "prior_title"
        elif aliases[title] > 1:
            reason = "alias"
        else:
            retained.append(key)
            continue
        removed[reason] += 1
    retained.sort(key=lambda k: prior.audit.digest("vf-index|"+k))
    n, tail = divmod(len(retained), 204)
    removed["remainder"] = tail
    require(len(documents) == sum(removed.values())+204*n, "Selection accounting")
    groups, queries, candidates = [], {}, {}
    for j in range(n):
        batch = retained[204*j:204*(j+1)]
        seeds = batch[:6]
        queries.update({p: titles[p] for p in seeds})
        pools = [[] for _ in range(9)]
        for i, p in enumerate(sorted(batch[6:], key=lambda k: prior.audit.digest("vf-index-pool|"+k))):
            pools[i % 9].append(p)
            candidates[p] = titles[p]
        for pool in pools:
            require(len(pool) == 22, "Pool size")
            pool.sort(key=lambda k: prior.audit.digest("vf-index-tie|"+k))
        groups.append([seeds, pools])
    weights = [[int(i in cols) for i in range(5)] for cols in prior.METHODS]
    inventory = dict(records=len(documents), historical_ids=len(ids), historical_titles=len(old),
                     removed=removed, eligible=len(retained), reviews=len(queries), topics=n,
                     candidates=len(candidates), pool_sizes=[list(map(len, pools)) for _, pools in groups],
                     methods=prior.audit.METHODS, weights=weights, titles_sha256=fingerprint([queries, candidates]),
                     assignment_sha256=fingerprint(groups), source_sha256=fingerprint(manifest),
                     exclusions_sha256=fingerprint(omitted))
    return inventory, groups, queries, candidates


def scores(query, seed, pool, titles, broader, strict):
    # The original hash order is the secondary key for every exact tie.
    positions = prior.audit.positions(query, [titles[p] for p in pool])
    reciprocal = [[10**9//(60+x) for x in row] for row in positions]
    values = {key: [] for key in ("rows", "strict")}
    for cols in prior.METHODS:
        weighted = [sum(v[i] for i in cols) for v in reciprocal]
        top = sorted(range(len(pool)), key=lambda j: (-weighted[j], j))[:10]
        for key, labels in (("rows", broader), ("strict", strict)):
            hits = sum(not labels[seed].isdisjoint(labels[pool[i]]) for i in top)
            values[key].append(1000*hits)
    return values


def verify(folder, base=BASE):
    folder, base = Path(folder).resolve(), Path(base).resolve()
    manifest, documents = records(folder)
    prior_records = exclusions(folder)
    inventory, groups, queries, papers = assignment(manifest, documents, prior_records)
    require(groups, "No complete groups")
    require(prior.audit.equals(inventory, read(base/"inventory.json")), "Inventory mismatch")
    panel = read(base/"panel.json")
    require(set(panel) == {"meta", "rows", "strict"} and prior.audit.equals(panel["meta"], inventory),
            "Unexpected panel metadata")
    for label in ("rows", "strict"):
        require(type(panel[label]) is list and len(panel[label]) == len(groups), "Panel size "+label)

    # Labels enter only after validation of the entire sample and its ordering.
    strict, broader = {}, {}
    for p in queries.keys() | papers.keys():
        row = documents[p]
        for field in ("descriptors", "qualified"):
            labels = row[field]
            require(type(labels) is list and all(type(v) is str and v and v.strip() == v for v in labels),
                    "Invalid descriptor list")
        strict[p] = set(row["descriptors"])
        broader[p] = strict[p].union(row["qualified"])
    count = 0
    for number, (seeds, pools) in enumerate(groups, 1):
        expected = {"rows": [], "strict": []}
        for seed in seeds:
            values = [scores(queries[seed], seed, pool, papers, broader, strict) for pool in pools]
            for label in expected:
                expected[label].append([v[label] for v in values])
                count += sum(len(v[label]) for v in values)
        for label, reviews in expected.items():
            wanted = dict(topic=number, reviews=reviews)
            require(prior.audit.equals(wanted, panel[label][number-1]), f"Changed {label} group {number}")
    return dict(records=len(documents), pages=len(manifest["pages"]), groups=len(groups), reviews=len(queries),
                candidates=len(papers), scores=count, scores_per_endpoint=count//2, disagreements=0,
                assignment_sha256=inventory["assignment_sha256"], source_sha256=inventory["source_sha256"],
                exclusions_sha256=inventory["exclusions_sha256"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Directory with archived source pages and exclusions")
    parser.add_argument("--base", type=Path, default=BASE, help="Directory with the inventory and panel")
    args = parser.parse_args()
    print(json.dumps(verify(args.folder, args.base), sort_keys=True, indent=2))
