"""Make a text-free screening benchmark from the pinned SYNERGY+ release."""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import csv
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

from .screen_partition import _article, families, partition

RELEASE = "d6c46f32bd0e325a64eafa9da6dd3bdb9db5579f"
BASE = Path(__file__).resolve().parents[2] / "docs/rsi/screening-study"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def select(folder):
    with (folder / "labels.csv").open(encoding="utf-8-sig", newline="") as f:
        labels = {_article(r["openalex_id"]): int(r["label_included"]) for r in csv.DictReader(f)}
    if set(labels.values()) - {0, 1}:
        raise ValueError("Nonbinary label")
    volumes = sorted(folder.glob("works_*.zip"))
    if not volumes:
        raise ValueError(f"No work files for {folder.name}")
    docs, seen = {}, set()
    stats = Counter(total=len(labels), included=sum(labels.values()))
    for volume in volumes:
        with ZipFile(volume) as z:
            for member in sorted(z.namelist()):
                if not member.endswith(".json"):
                    continue
                for record in json.loads(z.read(member)):
                    key = _article(record["id"])
                    if key not in labels:
                        stats["unmatched"] += 1
                        continue
                    if key in seen:
                        stats["duplicate"] += 1
                        continue
                    seen.add(key)
                    index = record.get("abstract_inverted_index_cleaned")
                    if (record.get("open_access") or {}).get("is_oa") is not True:
                        stats["not_oa"] += 1
                    elif not index or sum(map(len, index.values())) < 20:
                        stats["short_or_missing"] += 1
                    else:
                        docs[key] = (record.get("title") or "", index)
    stats["not_in_archive"] = len(labels) - len(seen)
    return docs, {key: labels[key] for key in sorted(docs)}, dict(stats)


def inventory(folder):
    _, labels, stats = select(folder)
    files = {file.name: digest(file) for file in sorted(folder.iterdir())
             if file.name in {"metadata.json", "labels.csv"} or file.match("works_*.zip")}
    return folder.name, labels, dict(stats, sha256=files, oa=len(labels), oa_included=sum(labels.values()))


def eligible(labels):
    return len(labels) >= 100 and sum(labels.values()) >= 4


def make_split(raw, workers):
    mapping = families(raw)
    if len(mapping) != 119:
        raise ValueError("Incomplete release")
    entries, samples = {}, {}
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for name, labels, stats in pool.map(inventory, [raw / key for key in mapping]):
            entries[name] = dict(stats, family=mapping[name], status="initial_exclusion")
            if eligible(labels):
                samples[name] = labels
    parts = partition({k: list(v) for k, v in samples.items()}, mapping)
    for name, part in parts.items():
        removed = set(part["drop"])
        rest = {k: v for k, v in samples[name].items() if k not in removed}
        entries[name].update(part, n=len(rest), positives=sum(rest.values()),
                             status="use" if eligible(rest) else "after_dedup_exclusion")
    return {"release": RELEASE, "reviews": entries}


def make_review(args):
    from .screen_scores import scores

    raw, name, info, destination = args
    folder = raw / name
    if any(digest(folder / f) != h for f, h in info["sha256"].items()):
        raise ValueError(f"Archive changed for {name}")
    docs, labels, _ = select(folder)
    for key in info["drop"]:
        del docs[key], labels[key]
    if len(labels) != info["n"] or sum(labels.values()) != info["positives"]:
        raise ValueError("Cohort changed")
    seed = min((k for k in labels if labels[k]), key=lambda k: sha256(
        ("vf-seed-v1|" + name + "|" + k).encode()).digest())
    ranks = scores(docs, labels, seed)
    full = [*ranks["prefix"], *ranks["order"]]
    if full[0] != seed or len(full) != len(docs) or set(full) != set(docs):
        raise ValueError("Incomplete ranking")
    static = {k: i for i, k in enumerate(full)}
    bm25 = {k: i for i, k in enumerate([seed, *ranks["bm25"]])}
    tail = {k: values for k, *values in ranks["rows"]}
    if set(tail) != set(ranks["order"]) or len(ranks["prefix"]) != len(labels) // 10:
        raise ValueError("Pilot contamination")
    file = destination / (name + ".csv")
    with file.open("x", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow("work,label,initial,bm25,seed,lexical,title,positive,contrast,bayes".split(","))
        for k in sorted(labels):
            writer.writerow([k, labels[k], static[k], bm25[k], *tail.get(k, [""] * 6)])
    return name, digest(file)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("--output", type=Path, default=BASE)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--inventory", action="store_true")
    args = parser.parse_args()
    dest = args.output
    dest.mkdir(parents=True, exist_ok=True)
    manifest = dest / "corpus.json"
    if not manifest.exists():
        corpus = make_split(args.raw, args.workers)
        with manifest.open("x", encoding="utf-8", newline="\n") as stream:
            print(json.dumps(corpus, sort_keys=True, indent=2), file=stream)
    else:
        corpus = json.loads(manifest.read_bytes())
    entries = corpus["reviews"]
    print(Counter(r["status"] for r in entries.values()), flush=True)
    groups = {r["group"] for r in entries.values() if r["status"] == "use"}
    print({g: len({r["family"] for r in entries.values() if r.get("group") == g and r["status"] == "use"})
           for g in sorted(groups)}, flush=True)
    if args.inventory:
        return
    if len(groups) != 13:
        raise ValueError("At least one empty block")
    directory = dest / "rankings"
    directory.mkdir(exist_ok=True)
    jobs = [(args.raw, name, info, directory) for name, info in sorted(entries.items()) if info["status"] == "use"]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        hashes = dict(pool.map(make_review, jobs))
    with (dest / "rankings.json").open("x", encoding="utf-8", newline="\n") as f:
        print(json.dumps(hashes, sort_keys=True, indent=2), file=f)


if __name__ == "__main__":
    main()
