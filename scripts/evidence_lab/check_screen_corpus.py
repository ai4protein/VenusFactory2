"""Read-only structural checks for the locked, text-free screening corpus.

Optional --raw verifies file bytes and source labels without unpacking any
work volume. No method performance, cut-off yield or recall is calculated.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import re

BASE = Path(__file__).resolve().parents[2] / "docs/rsi/screening-study"
RELEASE = "d6c46f32bd0e325a64eafa9da6dd3bdb9db5579f"
HEADER = "work label initial bm25 seed lexical title positive contrast bayes".split()
ROLES = tuple(f"g{i}-{stage}" for i in range(1, 5) for stage in ("gate", "audit", "feedback"))
WORK = re.compile(r"W[0-9]+")
HEX = re.compile(r"[0-9a-f]{64}")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def _unique(pairs):
    result = dict(pairs)
    check(len(result) == len(pairs), "Duplicate JSON field")
    return result


def _json(path):
    return json.loads(path.read_bytes(), object_pairs_hook=_unique)


def _digest(path):
    value = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def _uint(text):
    check(re.fullmatch(r"(?:0|[1-9][0-9]*)", text), "Invalid integer")
    return int(text)


def _assignment(entries):
    families = {item["family"] for item in entries.values()
                if item["oa"] >= 100 and item["oa_included"] >= 4}
    ordered = sorted(families, key=lambda key: sha256(f"vf-screen-v1|{key}".encode()).hexdigest())
    n_test = (2 * len(ordered) + 4) // 5
    return {name: ("test" if i >= len(ordered) - n_test else ROLES[i % 12])
            for i, name in enumerate(ordered)}


def _inventory(entries):
    check(len(entries) == 119, "Incomplete release")
    for name, item in entries.items():
        check(re.fullmatch(r"[a-zA-Z0-9_-]+", name), "Invalid review key")
        family = item["family"]
        check(family in entries and entries[family]["family"] == family and family <= name, "Bad family key")
        hashes = item["sha256"]
        volumes = set(hashes) - {"labels.csv", "metadata.json"}
        check(len(hashes) == len(volumes) + 2 and volumes
              and all(re.fullmatch(r"works_[0-9]+\.zip", f) for f in volumes)
              and all(HEX.fullmatch(h) for h in hashes.values()), "Invalid release file lock")
        for k in ("total", "included", "oa", "oa_included", "not_in_archive", "not_oa",
                  "short_or_missing", "duplicate", "unmatched", "n", "positives"):
            check(type(item.get(k, 0)) is int and item.get(k, 0) >= 0, "Invalid inventory count")
        check(item["total"] == item["oa"] + sum(item.get(k, 0) for k in
              ("not_in_archive", "not_oa", "short_or_missing")), "Inconsistent archive exclusions")
        check(item["oa_included"] <= item["oa"] and 0 <= item["included"] - item["oa_included"]
              <= item["total"] - item["oa"], "Inconsistent source label totals")

    check(sum(len(entry["sha256"]) for entry in entries.values()) == 359, "Missing release files")
    assignment = _assignment(entries)
    removed = defaultdict(set)
    for item in entries.values():
        if item["oa"] < 100 or item["oa_included"] < 4:
            check(item["status"] == "initial_exclusion"
                  and not {"group", "drop", "n", "positives"}.intersection(item), "Invalid initial exclusion")
            continue
        check(item["group"] == assignment[item["family"]], "Family allocation mismatch")
        drop = item["drop"]
        check(isinstance(drop, list) and drop == sorted(set(drop))
              and all(WORK.fullmatch(k) for k in drop), "Invalid drop list")
        for key in drop:
            removed[key].add(item["family"])
        check(item["n"] + len(drop) == item["oa"] and item["positives"] <= item["n"]
              and 0 <= item["oa_included"] - item["positives"] <= len(drop), "Invalid removal counts")
        status = "use" if item["n"] >= 100 and item["positives"] >= 4 else "after_dedup_exclusion"
        check(item["status"] == status, "Wrong exclusion after deduplication")
    check(all(len(families) >= 2 for families in removed.values()), "Unshared work in drop list")
    return set(removed)


def _midranks(values):
    # Contiguous ties have the average of their occupied ranks. If adjacent
    # blocks round to the same integer, their combined average rounds there too.
    n = sum(values.values())
    offset = 0
    for score, count in sorted(values.items()):
        expected = (1000 * (2 * offset + count - 1) + n - 1) // (2 * (n - 1))
        check(score == expected, "Invalid scaled midrank")
        offset += count


def _ranking(path, name, info):
    labels = {}
    n = info["n"]
    initial, bm25 = [None] * n, [None] * n
    features = [Counter() for _ in HEADER[4:]]
    last = ""
    with path.open(encoding="utf-8", newline="") as stream:
        rows = csv.reader(stream, strict=True)
        check(next(rows, None) == HEADER, "Unexpected ranking header")
        for row in rows:
            check(len(row) == len(HEADER), "Ragged ranking row")
            key, label, first, second, *tail = row
            check(WORK.fullmatch(key) and key > last, "Duplicate, malformed or unsorted work")
            last = key
            check(label in ("0", "1"), "Invalid binary label")
            labels[key] = int(label)
            i, j = _uint(first), _uint(second)
            check(i < n and j < n and initial[i] is None and bm25[j] is None, "Invalid rank permutation")
            if i < n // 10:
                check(not any(tail), "Unexpected feature in common prefix")
                initial[i] = bm25[j] = (key, None)
            else:
                check(all(tail), "Missing tail feature")
                values = [_uint(t) for t in tail]
                for bins, value in zip(features, values, strict=True):
                    check(value <= 1000, "Feature out of range")
                    bins[value] += 1
                initial[i], bm25[j] = (key, values[0]), (key, values[1])
    check(len(labels) == n and sum(labels.values()) == info["positives"], "Wrong ranking label counts")
    expected = min((key for key, label in labels.items() if label),
                   key=lambda key: sha256(f"vf-seed-v1|{name}|{key}".encode()).hexdigest())
    check(initial[0][0] == bm25[0][0] == expected, "Seed selection mismatch")
    for order in (initial, bm25):
        ranks = [score for _, score in order if score is not None]
        check(ranks == sorted(ranks, reverse=True), "Tail disagrees with reference order")
    for values in features:
        _midranks(values)
    return labels


def _doi(record):
    text = record.get("doi") or ""
    return re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", text.strip().lower())


def _source_families(entries, names, works):
    # Independent graph traversal over the full release, before eligibility.
    graph = {k: set() for k in entries}
    for a, b in combinations(entries, 2):
        if any(x and x == y for x, y in zip(names[a], names[b], strict=True)) or (
            5 * len(works[a].intersection(works[b])) >= min(len(works[a]), len(works[b]))
        ):
            graph[a].add(b)
            graph[b].add(a)
    unseen = set(graph)
    while unseen:
        root = min(unseen)
        todo = [root]
        while todo:
            name = todo.pop()
            if name in unseen:
                unseen.remove(name)
                check(entries[name]["family"] == root, "Source family mismatch")
                todo.extend(graph[name])


def _verify_raw(raw, entries, rankings):
    check({p.name for p in raw.iterdir() if p.is_dir()} == set(entries), "Raw reviews mismatch")
    counts = Counter(files=0, metadata_total_disagreements=0, metadata_included_disagreements=0)
    keys, sources = {}, {}
    for name, info in entries.items():
        folder = raw / name
        files = {"labels.csv", "metadata.json", *(p.name for p in folder.glob("works_*.zip"))}
        check(files == set(info["sha256"]), "Unexpected source files")
        for filename in files:
            check(_digest(folder / filename) == info["sha256"][filename], "Raw SHA256 mismatch")
            counts["files"] += 1
        meta = _json(folder / "metadata.json")
        check(meta["key"] == name, "Source identity mismatch")
        data = meta["data"]
        keys[name] = (re.sub(r"_(19|20)[0-9]{2}([_-]?[a-z0-9]+)?$", "", name.lower()),
                      _doi(meta["publication"]), _doi(data))
        labels = {}
        with (folder / "labels.csv").open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            check(len(reader.fieldnames) == len(set(reader.fieldnames)), "Duplicate source columns")
            for row in reader:
                key = re.sub(r"^https?://openalex\.org/", "", row["openalex_id"].strip(), flags=re.I).upper()
                check(WORK.fullmatch(key) and key not in labels, "Invalid source work")
                check(row["label_included"] in ("0", "1"), "Invalid source inclusion label")
                labels[key] = int(row["label_included"])
        check(len(labels) == info["total"] and sum(labels.values()) == info["included"], "Source count mismatch")
        counts["metadata_total_disagreements"] += data.get("n_records") != len(labels)
        counts["metadata_included_disagreements"] += data.get("n_records_included") != info["included"]
        sources[name] = set(labels)
        if "drop" in info:
            check(set(info["drop"]) <= sources[name], "Dropped work absent from source")
            check(sum(labels[k] for k in info["drop"]) + info["positives"] == info["oa_included"],
                  "Dropped label mismatch")
        if info["status"] == "use":
            check(all(labels.get(k) == v for k, v in rankings[name].items()), "Published label mismatch")
    _source_families(entries, keys, sources)
    return dict(counts)


def audit(base=BASE, *, raw=None):
    base = Path(base)
    corpus = _json(base / "corpus.json")
    check(corpus["release"] == RELEASE, "Unexpected release")
    entries = corpus["reviews"]
    removed = _inventory(entries)
    expected = {k for k, item in entries.items() if item["status"] == "use"}
    hashes = _json(base / "rankings.json")
    folder = base / "rankings"
    check(set(hashes) == expected and {p.name for p in folder.glob("*.csv")} ==
          {name + ".csv" for name in expected}, "Ranking inventory mismatch")
    owners, observed, rankings = {}, {}, {}
    groups = defaultdict(list)
    for name in sorted(expected):
        info = entries[name]
        path = folder / (name + ".csv")
        check(_digest(path) == hashes[name], "Ranking SHA256 mismatch")
        labels = _ranking(path, name, info)
        groups[info["group"]].append(name)
        if raw is not None:
            rankings[name] = labels
        for key, label in labels.items():
            check(key not in removed, "Dropped work retained")
            check(owners.setdefault(key, info["family"]) == info["family"], "Work spans review families")
            observed[key] = observed.get(key, 0) | (1 << label)
    check(set(groups) == {*ROLES, "test"}, "Missing evaluation group")
    by_group = {}
    for group in (*ROLES, "test"):
        members = [entries[name] for name in groups[group]]
        n = sum(e["n"] for e in members)
        positive = sum(e["positives"] for e in members)
        by_group[group] = {"reviews": len(members), "families": len({e["family"] for e in members}),
                           "rows": n, "label_0": n - positive, "label_1": positive}
    report = {
        "release": RELEASE, "corpus_sha256": _digest(base / "corpus.json"),
        "rankings_sha256": _digest(base / "rankings.json"),
        "reviews": len(entries), "families": len({e["family"] for e in entries.values()}),
        "statuses": dict(Counter(e["status"] for e in entries.values())),
        "source_rows": sum(e["total"] for e in entries.values()),
        "retained_rows": sum(g["rows"] for g in by_group.values()),
        "retained_label_0": sum(g["label_0"] for g in by_group.values()),
        "retained_label_1": sum(g["label_1"] for g in by_group.values()),
        "dropped_works": len(removed), "dropped_rows": sum(len(e.get("drop", [])) for e in entries.values()),
        "retained_works": len(owners), "retained_works_with_both_labels": sum(v == 3 for v in observed.values()),
        "retained_families": len(set(owners.values())), "groups": by_group,
    }
    if raw is not None:
        report["source_check"] = _verify_raw(Path(raw), entries, rankings)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=BASE)
    parser.add_argument("--raw", type=Path, help="Verify original labels, families and checksums without opening ZIPs")
    args = parser.parse_args()
    print(json.dumps(audit(args.directory, raw=args.raw), indent=2))
