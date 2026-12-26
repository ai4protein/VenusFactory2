"""Supplementary fixed and iterative ASReview references for sealed test families."""
from __future__ import annotations

import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import csv
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import platform
import random
import socket
from statistics import mean
import sys
from unittest.mock import patch

from . import screen_corpus as corpus
from . import screen_release as release
from .screen_scores import scores

SEED = 137
ARMS = {"fixed": 1, "iterative": 4}
PACKAGES = ("asreview", "numpy", "pandas", "scipy", "scikit-learn")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def abstract(index):
    """Restore token order in memory. No reconstructed strings are persisted."""
    return " ".join(w for _, w in sorted((i, w) for w, positions in index.items() for i in positions))


def official(docs):
    """Make an ASReview ranker for one arm. Only text and IDs are supplied here."""
    import requests_cache
    # An unrelated dataset loader installs an HTTP cache during import. Disable
    # that side effect only. No changes are made to any ASReview scoring classes.
    with patch.object(requests_cache, "install_cache", return_value=None):
        from asreview import ActiveLearningCycle
        from asreview.models.balancers import Balanced
        from asreview.models.classifiers import NaiveBayes
        from asreview.models.feature_extractors import Tfidf
        from asreview.models.queriers import Max
    import numpy as np
    import pandas as pd

    check(version("asreview") == "3.3", "Expected ASReview 3.3")
    keys = sorted(docs)
    position = {k: i for i, k in enumerate(keys)}
    texts = pd.DataFrame([(docs[k][0], abstract(docs[k][1])) for k in keys], columns=["title", "abstract"])
    random.seed(SEED)
    np.random.seed(SEED)
    x = Tfidf().fit_transform(texts)

    def rank(known, remaining):
        # Fresh classifier and class weights at each update. Max uses stable
        # descending probability order on a lexicographically sorted ID list.
        random.seed(SEED)
        np.random.seed(SEED)
        model = ActiveLearningCycle(querier=Max(), classifier=NaiveBayes(), balancer=Balanced())
        model.fit(x[[position[k] for k in known]], np.asarray(list(known.values()), dtype=int))
        indices = model.rank(x[[position[k] for k in remaining]])
        return [remaining[i] for i in indices]

    return rank


class MaskedPool:
    """Expose only newly selected labels, once per paper and within budget."""

    def __init__(self, labels, budget):
        self.__labels = labels
        self.__budget = budget
        self.seen = {}

    def reveal(self, ids):
        check(len(set(ids)) == len(ids) and self.seen.keys().isdisjoint(ids), "Repeated selection")
        check(len(self.seen) + len(ids) <= self.__budget, "Reading budget exceeded")
        self.seen.update({k: self.__labels[k] for k in ids})


def screen(docs, labels, prefix, tail, batches, *, factory=official):
    """The model receives a copy of the known labels and the sorted unread IDs."""
    n = len(docs)
    budget = n // 5
    check(len(prefix) == n // 10 and len(prefix) + len(tail) == n and set(prefix + tail) == set(docs),
          "Invalid initial order")
    check(batches in (1, 4), "Unexpected update schedule")
    pool = MaskedPool(labels, budget)
    pool.reveal(prefix)
    check(pool.seen[prefix[0]] == 1, "The first paper must be a known inclusion")
    warm = []
    while len(set(pool.seen.values())) < 2 and len(pool.seen) < budget:
        key = tail[len(warm)]
        pool.reveal([key])
        warm.append(key)
    remaining = sorted(set(docs) - pool.seen.keys())
    count, extra = divmod(budget - len(pool.seen), batches)
    rank = factory(docs) if count or extra else None
    steps = []
    for b in range(batches):
        size = count + int(b < extra)
        if not size:
            break
        order = rank(pool.seen.copy(), tuple(remaining))
        check(len(order) == len(remaining) and set(order) == set(remaining), "Incomplete ranking")
        selected = order[:size]
        steps.append(list(selected))
        pool.reveal(selected)
        remaining = [k for k in remaining if k not in pool.seen]
    check(len(pool.seen) == budget, "Incomplete screening")
    return dict(warm=warm, batches=steps, hits=sum(pool.seen.values()) - 1)


def _recover(base, raw, name, info):
    """Verify the test archive, original seed and exact prefix before fitting either arm."""
    check(info["status"] == "use" and info["group"] == "test", "Unexpected split")
    folder = raw / name
    files = {p.name: corpus.digest(p) for p in folder.iterdir()
             if p.name in ("metadata.json", "labels.csv") or p.match("works_*.zip")}
    check(files == info["sha256"], "Source archive changed")
    docs, labels, _ = corpus.select(folder)
    for k in info["drop"]:
        del docs[k], labels[k]
    check(len(docs) == info["n"] and sum(labels.values()) == info["positives"], "Cohort mismatch")
    seed = min((k for k, y in labels.items() if y),
               key=lambda k: sha256(("vf-seed-v1|" + name + "|" + k).encode()).digest())
    with (base / "rankings" / (name + ".csv")).open(encoding="utf8", newline="") as file:
        rows = sorted(csv.DictReader(file), key=lambda r: int(r["initial"]))
    ids = [r["work"] for r in rows]
    check(ids[0] == seed and set(ids) == set(docs) and len(ids) == len(docs), "Changed IDs or seed")
    check(all(labels[r["work"]] == int(r["label"]) for r in rows), "Changed labels")
    prefix = ids[:len(ids) // 10]
    # Recompute with a restricted mapping. An accidental read outside this prefix fails.
    ranking = scores(docs, {k: labels[k] for k in prefix}, seed)
    check(ranking["prefix"] == prefix and ranking["prefix"] + ranking["order"] == ids,
          "Shared ordering changed")
    return docs, labels, prefix, ranking["order"]


def _worker(args):
    base, raw, name, info, lock = args
    result = dict(review=name, family=info["family"])
    try:
        with patch.object(socket.socket, "connect", side_effect=PermissionError("Offline only")), \
             patch.object(socket, "getaddrinfo", side_effect=PermissionError("Offline only")):
            check(corpus.digest(base / "locked.json") == lock, "Trial seal changed")
            docs, labels, prefix, tail = _recover(base, raw, name, info)
            total = info["positives"] - 1
            result.update(n=len(docs), budget=len(docs) // 5, prefix=prefix,
                          pilot_hits=sum(labels[k] for k in prefix) - 1, total=total)
            for arm, batches in ARMS.items():
                measured = screen(docs, labels, prefix, tail, batches)
                result[arm] = dict(measured, recall=measured["hits"] / total)
            check(result["fixed"]["warm"] == result["iterative"]["warm"], "Inconsistent startup")
        return result
    except Exception as exc:
        # A parser exception can include text from the original record.
        return dict(review=name, family=info["family"], error=type(exc).__name__)


def summarize(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["family"]].append(row)
    complete = [r for r in rows if "error" not in r]
    check(len({r["review"] for r in rows}) == len(rows) > 0, "Missing or repeated reviews")
    report = dict(reviews=len(rows), complete=len(complete), families=len(groups),
                  coverage=len(complete) / len(rows), family_means=None, macro=None)
    if len(complete) == len(rows):
        means = {f: {a: mean(r[a]["recall"] for r in sample) for a in ARMS}
                 for f, sample in sorted(groups.items())}
        macro = {a: mean(x[a] for x in means.values()) for a in ARMS}
        macro["iterative_minus_fixed"] = macro["iterative"] - macro["fixed"]
        report.update(family_means=means, macro=macro)
    return report


def run(base, raw, workers=1):
    base, raw = Path(base).resolve(), Path(raw).resolve()
    check(workers in (1, 2), "Use one or two processes")
    check((base / "locked.json").is_file(), "No trial seal")
    lock = corpus.digest(base / "locked.json")
    reviews = release.read_test(base)["test"]
    manifest = json.loads((base / "corpus.json").read_bytes())["reviews"]
    expected = sorted(k for k, v in manifest.items() if v["status"] == "use" and v["group"] == "test")
    check(sorted(r.key for r in reviews) == expected and expected, "Incomplete test set")
    del reviews
    env = dict(python=platform.python_version(), system=platform.system(), machine=platform.machine(),
               packages={p: version(p) for p in PACKAGES})
    jobs = [(base, raw, name, manifest[name], lock) for name in expected]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        rows = list(pool.map(_worker, jobs))
    check(corpus.digest(base / "locked.json") == lock, "Seal changed during evaluation")
    return dict(seed=SEED, workers=workers, environment=env, lock=lock, results=rows, summary=summarize(rows))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("raw", type=Path)
    cli.add_argument("--directory", type=Path, default=corpus.BASE)
    cli.add_argument("--workers", type=int, choices=(1, 2), default=1)
    cli.add_argument("--output", type=Path, required=True)
    args = cli.parse_args()
    if args.output.exists():
        cli.error("Choose a new output path to retain earlier results")
    result = run(args.directory, args.raw, args.workers)
    with args.output.open("x", encoding="utf8", newline="\n") as stream:
        json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps(result["summary"], sort_keys=True))
    sys.exit(int(result["summary"]["coverage"] < 1))
