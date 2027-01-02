"""Admit or stop a private annotation study. Never compute an evaluation flag."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import acquire
from acquire import HERE, content, digest, encoded, need, write
import linkage
import mention_split
import records
import review_inputs

LIMIT = 32*2**20
METHOD = ("SAMPLE.md", "ANALYSIS.md", "acquire.py", "linkage.py", "mention_split.py",
          "records.py", "review_inputs.py", "mention_intake.py")


def signature():
    return {name: digest(content(HERE, name, 262144)) for name in METHOD}


def checked(folder, name, expected):
    data = content(folder, name, LIMIT)
    need(digest(data) == expected, "Wrong file digest")
    return data


def store(folder, name, raw, save):
    if save:
        write(folder, name, raw)
    need(content(folder, name, LIMIT) == raw)
    return digest(raw)


def protect(folder):
    root = HERE.parents[2]
    need(folder == folder.resolve() and folder.is_dir() and not folder.is_symlink())
    need(root not in folder.parents and root != folder, "Use a private directory")
    return folder


def query(items):
    papers = list(items)
    values, groups = records.queries(papers)
    numbers = {v.ticket: v.number for v in papers}
    need(all(records.med_key(v) in values[k] for k, v in numbers.items()))
    return encoded(values), encoded(numbers), groups


def identity(folder, items, archive, save):
    raw, numbers, groups = query(items)
    need(set(linkage.identity(raw)) == set(json.loads(numbers)))
    keys = store(folder, "identity.local", raw, save)
    med = store(folder, "numbers.local", numbers, save)
    record = encoded(dict(method=signature(), source=archive, query=keys, numbers=med, groups=groups))
    return store(folder, "identity.json", record, save)


def allocate(folder, items, archive, index, exchange, save):
    docs = list(items)
    need(identity(folder, docs, archive, False) == index)
    previous = json.loads(checked(folder, "identity.json", index))
    keys = checked(folder, "identity.local", previous["query"])
    incoming = checked(folder, "intersection.local", exchange)
    excluded, graph = linkage.screen(keys, incoming)
    report, fit, policy, sealed = mention_split.plan(docs, linkage.identity(keys), excluded)
    audit = review_inputs.review(docs, excluded, report, fit, policy, sealed)
    need(audit == digest(encoded(report)))
    need(graph["articles"]-graph["retained"] == len(excluded))
    need(sum(row.get("excluded", 0) for row in report["counts"].values()) == len(excluded))
    for name, value in (("fit", fit), ("policy", policy), ("hidden", sealed)):
        need(store(folder, name+".local", encoded(value), save) == report["fingerprints"][name])
    receipt = dict(identity=index, archive=archive, graph=graph, reviewed=audit, roles=report)
    seal = store(folder, "eligibility.json", encoded(receipt), save)
    return receipt, seal


def check(folder, raw, admission, key, archive):
    need(__debug__)
    protect(folder)
    protect(raw)
    need(raw != folder and raw not in folder.parents and folder not in raw.parents)
    acquire.run(raw, admission, key, fetch=False)
    proof = json.loads(checked(raw, "complete.json", archive))
    need(proof["status"]["ok"] == 557 and proof["version"] == acquire.VERSION)
    return records.records(raw)


def process(folder, raw, admission, key, archive, save, index=None, exchange=None):
    items = check(folder, raw, admission, key, archive)
    if index is None:
        need(exchange is None and (not save or not any(folder.iterdir())))
        return {"query": identity(folder, items, archive, save)}
    need(exchange is not None)
    report, seal = allocate(folder, items, archive, index, exchange, save)
    roles = report["roles"]
    return dict(eligibility=seal, failures=roles["failures"], admitted=roles["admitted"],
                articles=roles["articles"], targets=roles["targets"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("raw", type=Path)
    parser.add_argument("admission", type=Path)
    parser.add_argument("key")
    parser.add_argument("archive")
    parser.add_argument("--save", action="store_true")
    parser.add_argument("--index")
    parser.add_argument("--exchange")
    args = parser.parse_args()
    print(encoded(process(**vars(args))).decode().strip())


if __name__ == "__main__":
    main()
