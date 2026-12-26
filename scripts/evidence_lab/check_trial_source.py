"""Reconstruct the sealed citation panel from local identifiers and title pages.

No acquisition or scoring implementation is imported. The independent rank
calculator used by the memory audit is shared with this verifier.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import gzip
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
from urllib.parse import urlencode

from scripts.evidence_lab import check_attribution_corpus as bio
from scripts.evidence_lab import check_memory_source as audit


ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "docs/rsi/trial-learning"
QUERY = ('SRC:MED AND PUB_TYPE:"Review" AND (TITLE:protein OR TITLE:proteins) '
         'AND FIRST_PDATE:[2025-01-01 TO 2025-12-31] AND OPEN_ACCESS:Y')
SERVICE = "https://www.ebi.ac.uk/europepmc/webservices/rest/"
HISTORY = "66013910de10a0548afd3f27b6e1dd16002610fe24a35c39aef5386fd22cf9c1"
SYNERGY = "8e089b8db1459020d9b603ee1b8bfa49b10a8d59cd3c5707d504bb393949a558"
TREC04 = "771e1d257201baae6d16f32b2813ff31aa0dffc7853b2b3d428a07a6c38a7ce9"
TREC05 = "62479267ad56ecca0f9a37d1c898a16207aa492c0d8b7f74daed6d659a3d2256"
CACHE = "3928a05700fbe44c6c11a72a75571a478052c42412d405b78b7c246c9535e22c"
METHODS = [(1,), tuple(range(5)), (0,), (2,), (3,), (4,), *combinations(range(5), 2)]
require = bio.require


def fingerprint(value):
    return audit.digest(json.dumps(value, separators=(",", ":"), ensure_ascii=False,
                                   sort_keys=True, allow_nan=False))


def _checked(path, expected):
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == expected, "Source checksum changed")
    return raw


def _id(value):
    key = audit._canonical(value)
    require(key is not None, "Malformed prior PMID")
    return key


def _qrels(raw):
    return {_id(line.split(None, 3)[2].decode("ascii")) for line in raw.splitlines() if line.strip()}


def _history(output):
    """Recreate the historical exclusion set without reading downstream decisions."""
    external = output / "screening-validation/clef-external"
    ids = {_id(x) for x in _checked(external/"synergy_excluded_pmid.txt", SYNERGY).decode().splitlines()}
    domains = ("dta", "intervention", "prognosis", "qualitative")
    for name in ("qrel_content_test.txt", "full.test.content.2018.qrels",
                 *(f"full.test.{d}.content.2019.qrels" for d in domains)):
        ids.update(_qrels((external/name).read_bytes()))

    path = output / "screening-validation/elicit"
    for name, expected in bio.DIGESTS.items():
        _checked(path/name, expected)
    for source, opener, field in (("bioasq.jsonl", open, "gold"),
                                  ("elicit_results.jsonl.gz", gzip.open, "candidates")):
        with opener(path/source, "rt", encoding="utf8") as fp:
            for row in map(json.loads, fp):
                for article in row[field]:
                    pid = bio.document(dict(pmid=article["pmid"], doi="", title=""))[0]
                    if pid:
                        ids.add(pid)

    for folder in ("scientist-review-v4/dataset", "scientist-protein-evidence-v5/input",
                   "scientist-codex-pilot/input"):
        with (output/folder/"records.jsonl").open(encoding="utf8") as fp:
            ids.update(_id(json.loads(s)["pmid"]) for s in fp)
    for folder in ("src/agent/scientist/evidence_lab/data", "docs/rsi/evidence-lab/external",
                   "docs/rsi/feedback-study", "docs/rsi/feedback-study/reserve",
                   "docs/rsi/decision-study", "docs/rsi/decision-study/transfer",
                   "docs/rsi/decision-study/challenge"):
        with (ROOT/folder/"records.csv").open(encoding="utf8", newline="") as fp:
            for row in csv.DictReader(fp):
                prefix, _, number = row["id"].partition("/")
                require(prefix == "MED", "Non-MED prior document")
                ids.add(_id(number))
    ordered = sorted(ids, key=int)
    require(audit.digest("\n".join(ordered) + "\n") == HISTORY, "Historical exclusion mismatch")
    return ids


def exclusions(folder):
    ids = _history(folder.parent)
    memory = folder.parent / "memory-validation"
    release = _checked(memory/"RELISH_v1.json.gz", audit.ARCHIVE)
    for row in json.loads(gzip.decompress(release)):
        ids.add(_id(row["pmid"]))
        ids.update(_id(x) for subset in row["response"].values() for x in subset)
    ids.update(_qrels(_checked(memory/"trec05/genomics.qrels.large.txt", TREC05)))
    ids.update(_qrels(_checked(folder/"04.qrels.txt", TREC04)))
    return ids


def records(folder, review=None):
    """Recreate each cache request fingerprint and check the complete page sequence."""
    hits, cursor, rows = None, "*", []
    for i in range(20):
        if review is None:
            path = folder/f"search-{i}.json"
            endpoint = "search"
            args = [("query", QUERY), ("cursorMark", cursor), ("resultType", "lite")]
        else:
            path = folder/"refs"/f"{review}-{i+1}.json"
            endpoint = f"MED/{review}/references"
            args = [("page", i+1)]
        uri = SERVICE + endpoint + "?" + urlencode(args + [("format", "json"), ("pageSize", 1000)])
        page = audit.read(path)
        require(page["url"] == audit.digest(uri), "Page request mismatch")
        if hits is None:
            hits = page["hits"]
        require(type(page["hits"]) is int and hits == page["hits"] and
                type(page["items"]) is list and len(page["items"]) <= 1000, "Page count changed")
        rows.extend(page["items"])
        if len(rows) == hits:
            return rows
        cursor = page["cursor"]
        require(len(rows) < hits and page["items"] and (review is not None or cursor),
                "Incomplete source pages")
    raise ValueError("Unfinished pagination")


def selection(docs, omit, limit=600):
    require(len({d["id"] for d in docs}) == len(docs), "Repeated search result")
    by_title = defaultdict(list)
    for d in docs:
        key = d["id"]
        title = bio.normalize_text(d["title"])
        if (d["source"] == "MED" and key == audit._canonical(key) and key not in omit
                and d["isOpenAccess"] == d["hasReferences"] == "Y"
                and d["firstPublicationDate"][:5] == "2025-"
                and any(t in ("protein", "proteins") for t in title.split())):
            by_title[title].append((audit.digest("vf-trial-seed|" + key), key))
    first = sorted(min(records) for records in by_title.values())
    require(len(first) >= limit, "Insufficient query titles")
    return dict(hits=len(docs), eligible=sum(map(len, by_title.values())), unique=len(first),
                selected=[key for _, key in first[:limit]], query=QUERY)


def regroup(docs, cohort, references, omit):
    """Resolve PMID and title conflicts on sets of distinct citation edges."""
    selected = cohort["selected"]
    require(len(set(selected)) == len(selected) and set(selected) == set(references),
            "Incomplete bibliographies")
    all_titles = {x["id"]: bio.normalize_text(x["title"]) for x in docs}
    review_ids = {audit._canonical(x) for x in all_titles}
    forbidden = set(all_titles.values())
    require(len({all_titles[s] for s in selected}) == len(selected), "Repeated query title")
    edges, named = set(), set()
    names = defaultdict(set)
    invalid = empty = 0
    total = sum(map(len, references.values()))
    for seed, rows in references.items():
        for record in rows:
            pid = record["id"]
            if not isinstance(pid, str) or pid != audit._canonical(pid) or record["source"] != "MED":
                invalid += 1
                continue
            edges.add((seed, pid))
            value = bio.normalize_text(record["title"])
            if not value:
                empty += 1
                continue
            named.add((seed, pid))
            names[pid].add(value)

    degree = Counter(p for _, p in edges)
    matches = Counter(t for strings in names.values() for t in strings)
    loss = dict(noncanonical=invalid, no_title=empty, repeated=total-invalid-empty-len(named))
    for key, blacklist in (
        ("prior", omit), ("review_id", review_ids),
        ("inconsistent", {p for p in names if len(names[p]) > 1}),
        ("shared", {p for p in degree if degree[p] > 1}),
        ("alias", {p for p, labels in names.items() if any(matches[t] > 1 for t in labels)}),
        ("review_title", {p for p, labels in names.items() if labels & forbidden}),
    ):
        discarded = {edge for edge in named if edge[1] in blacklist}
        loss[key] = len(discarded)
        named -= discarded

    per_seed = Counter(s for s, _ in named)
    eligible = [s for s in selected if per_seed[s] >= 30]
    complete, extra = divmod(len(eligible), 6)
    used = eligible[:6*complete]
    loss["too_small"] = sum(n for n in per_seed.values() if n < 30)
    loss["remainder"] = sum(per_seed[s] for s in eligible[len(used):])
    index = {s: i//6 for i, s in enumerate(used)}
    owner = {p: s for s, p in named if s in index}
    queries = {s: all_titles[s] for s in used}
    papers = {p: next(iter(names[p])) for p in owner}
    require(len(papers) + sum(loss.values()) == total, "Citation flow mismatch")
    members = [[] for _ in range(complete)]
    for pid in sorted(owner, key=lambda p: audit.digest("vf-trial-pool|" + p)):
        members[index[owner[pid]]].append(pid)
    groups, sizes = [], []
    for i, candidates in enumerate(members):
        pools = [[] for _ in range(9)]
        for j, pid in enumerate(candidates):
            pools[j % 9].append(pid)
        for pool in pools:
            require(len(pool) >= 20, "Pool too small")
            pool.sort(key=lambda p: audit.digest("vf-trial-tie|" + p))
        groups.append([used[6*i:6*i+6], pools])
        sizes.append(list(map(len, pools)))

    stats = dict(search_hits=len(docs), selected=len(selected), historical_ids=len(omit),
                 references=total, removed=loss, minimum=30, eligible=len(eligible),
                 below_minimum=len(selected)-len(eligible), remainder=extra, reviews=len(used),
                 topics=complete, candidates=len(owner), pool_sizes=sizes, methods=audit.METHODS,
                 weights=[[int(i in cols) for i in range(5)] for cols in METHODS],
                 titles_sha256=fingerprint([queries, papers]), assignment_sha256=fingerprint([groups, owner]),
                 cohort_sha256=fingerprint(cohort), source_sha256=fingerprint([docs, references]))
    return stats, groups, queries, papers, owner


def evaluate(query, seed, pool, papers, owner):
    ranks = audit.positions(query, [papers[p] for p in pool])
    reciprocal = [[1_000_000_000 // (r + 60) for r in row] for row in ranks]
    result = []
    for cols in METHODS:
        order = sorted((-sum(values[j] for j in cols), i) for i, values in enumerate(reciprocal))
        credit = sum(10000 for _, i in order[:10] if owner[pool[i]] == seed)
        result.append(credit // 10)
    return result


def compare(parts, saved):
    stats, groups, queries, papers, owner = parts
    require(set(saved) == {"meta", "rows"} and audit.equals(stats, saved["meta"]),
            "Changed panel metadata")
    require(type(saved["rows"]) is list and len(groups) == len(saved["rows"]) > 0,
            "Group count mismatch")
    checked = errors = 0
    for t, (seeds, pools) in enumerate(groups, 1):
        row = saved["rows"][t-1]
        require(set(row) == {"topic", "reviews"} and type(row["topic"]) is int and row["topic"] == t
                and type(row["reviews"]) is list and len(row["reviews"]) == 6, "Group order or size changed")
        for seed, entries in zip(seeds, row["reviews"], strict=True):
            require(type(entries) is list and len(entries) == 9, "Wrong number of pools")
            for pool, values in zip(pools, entries, strict=True):
                require(type(values) is list and len(values) == 16, "Ranking count mismatch")
                expected = evaluate(queries[seed], seed, pool, papers, owner)
                errors += sum(type(v) is not int or v != x for v, x in zip(values, expected, strict=True))
                checked += len(values)
    require(not errors, f"Changed score cells: {errors}")
    return dict(groups=len(groups), reviews=len(queries), candidates=len(papers),
                scores=checked, disagreements=errors)


def verify(folder, base=BASE):
    saved, inventory = audit.read(base/"panel.json"), audit.read(base/"inventory.json")
    require(audit.equals(saved["meta"], inventory), "Panel differs from sealed inventory")
    omit = exclusions(folder)
    docs = records(folder)
    cohort = selection(docs, omit)
    require(audit.equals(cohort, audit.read(folder/"cohort.json")), "Query selection changed")
    references = {s: records(folder, s) for s in cohort["selected"]}
    parts = regroup(docs, cohort, references, omit)
    require(parts[0]["source_sha256"] == CACHE, "Changed title snapshot")
    return compare(parts, saved)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("--base", type=Path, default=BASE)
    args = cli.parse_args()
    print(json.dumps(verify(args.folder, args.base), sort_keys=True))
