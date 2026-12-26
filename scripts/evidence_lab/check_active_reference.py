"""Read-only reconstruction of the archived supplementary screening counts.

Uses selected IDs and the locked ranking tables. No model or raw archive is
loaded. The selection trace can establish consistency with the reading mask,
but cannot establish which features or labels a classifier actually consulted.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
from fractions import Fraction
from hashlib import sha256
from io import StringIO
import json
from math import hypot, isfinite, sqrt
from pathlib import Path
import re
from statistics import mean, stdev

BASE = Path(__file__).resolve().parents[2] / "docs/rsi/screening-study"
METHODS = ("fixed", "iterative")
FEATURES = ("seed", "lexical", "title", "positive", "contrast", "bayes")
CHAINS = range(1, 7)
T95 = 2.5705818356363146  # Two-sided t critical value for five degrees of freedom.


def check(condition, message):
    if not condition:
        raise ValueError(message)


def load(raw):
    def unique(pairs):
        obj = dict(pairs)
        check(len(obj) == len(pairs), "Duplicate JSON key")
        return obj
    return json.loads(raw, object_pairs_hook=unique)


def matches(expected, actual, label):
    if isinstance(expected, dict):
        check(isinstance(actual, dict) and expected.keys() == actual.keys(), label)
        for key in expected:
            matches(expected[key], actual[key], label + "/" + key)
    elif isinstance(expected, (Fraction, float)):
        check(type(actual) in (int, float) and isfinite(actual) and abs(float(expected)-actual) <= 1e-12, label)
    else:
        check(type(actual) == type(expected) and actual == expected, label)


def inputs(base):
    """Bind test identifiers and ranking digests to the same collection as the output."""
    lock = (base / "locked.json").read_bytes()
    dispatch = (base / "dispatch.json").read_bytes()
    seal, plan = load(lock), load(dispatch)
    check(sha256(dispatch).hexdigest() == seal["dispatch"], "Dispatch mismatch")
    slots = {f"g{g}-c{c}-{a}" for g in range(1, 5) for c in CHAINS
             for a in (("shared",) if g == 1 else ("feedback", "masked", "fixed"))}
    check(len(plan["order"]) == 60 and set(plan["order"]) == set(seal["calls"]) == slots, "Slot mismatch")
    for slot in slots:
        raw = (base / "calls" / (slot + ".json")).read_bytes()
        check(sha256(raw).hexdigest() == seal["calls"][slot], "Receipt mismatch")
    bound = {}
    for key in ("corpus.json", "rankings.json"):
        data = (base / key).read_bytes().replace(b"\r\n", b"\n")
        check(sha256(data).hexdigest() == plan["files"][key], key + " mismatch")
        bound[key] = load(data)
    doc = load((base / "active_results.json").read_bytes())
    check(doc["lock"] == sha256(lock).hexdigest(), "Reference uses a different seal")
    check(doc["seed"] == 137 and doc["environment"]["packages"]["asreview"] == "3.3", "Profile mismatch")
    reviews = {k: v for k, v in bound["corpus.json"]["reviews"].items()
               if v["status"] == "use" and v["group"] == "test"}
    check(all(k and Path(k).name == k and "/" not in k and "\\" not in k for k in reviews), "Invalid review key")
    return doc, reviews, bound["rankings.json"]


def verify_review(record, info, raw):
    name, group = record["review"], info["family"]
    rows = list(csv.DictReader(StringIO(raw.decode("utf-8-sig"))))
    n = len(rows)
    check(n == info["n"] and n >= 100, "Invalid pool size")
    prefix_size, budget = n//10, n//5
    order = sorted(rows, key=lambda r: int(r["initial"]))
    check([int(r["initial"]) for r in order] == list(range(n)), "Initial rank is not a permutation")
    ids = [r["work"] for r in order]
    labels = {r["work"]: int(r["label"]) for r in rows}
    check(len(labels) == n and all(re.fullmatch(r"W[0-9]+", k) for k in labels), "Invalid work identifier")
    check(set(labels.values()) <= {0, 1} and sum(labels.values()) == info["positives"] >= 4, "Invalid labels")
    seed = min((uid for uid in labels if labels[uid]),
               key=lambda uid: sha256(f"vf-seed-v1|{name}|{uid}".encode()).digest())
    check(ids[0] == seed, "Unexpected seed")
    prefix = ids[:prefix_size]
    total = sum(labels.values()) - 1
    pilot = sum(labels[uid] for uid in prefix) - 1
    baseline = dict(family=group, n=n, budget=budget, total=total, pilot_hits=pilot, prefix=prefix)
    for key, value in baseline.items():
        matches(value, record[key], name + "/" + key)
    # Reconstruct the shared extension using seed order, paying for every read.
    startup = prefix_size
    if pilot + 1 == prefix_size:
        while startup < budget and labels[ids[startup-1]]:
            startup += 1
    result = dict(family=group, budget=budget, pilot=pilot, target=total, warm=startup-prefix_size)
    for method, count in (("fixed", 1), ("iterative", 4)):
        data = record[method]
        check(data["warm"] == ids[prefix_size:startup], "Uncharged or incorrect startup")
        sizes = [len(range(i, budget-startup, count)) for i in range(count)]
        batches = data["batches"]
        check(type(batches) is list and all(type(b) is list for b in batches)
              and list(map(len, batches)) == [n for n in sizes if n], "Invalid batch schedule")
        read = set(ids[:startup])
        for batch in batches:
            ensure = set(batch)
            check(len(ensure) == len(batch) and ensure <= labels.keys() - read, "Repeated or unknown paper")
            read.update(ensure)
        check(len(read) == budget, "Budget mismatch")
        hits = sum(labels[k] for k in read if k != seed)
        matches(hits, data["hits"], "Hit count")
        matches(Fraction(hits, total), data["recall"], "Recall")
        result[method] = hits
    if startup < budget:
        first = record["iterative"]["batches"][0]
        check(first == record["fixed"]["batches"][0][:len(first)], "Inconsistent initial fit")
    # Return quantized data only for the six recorded G4 policies.
    tail = [(r["work"], labels[r["work"]], tuple(int(r[k]) for k in FEATURES)) for r in order[prefix_size:]]
    return result, tail


def g4_hits(item, tail, policy):
    weights = policy["high"] if item["pilot"] >= policy["cut"] else policy["low"]
    check(len(weights) == 6 and all(type(w) is int and 0 <= w <= 100 for w in weights)
          and sum(weights), "Invalid G4 weights")
    ranked = sorted((-sum(a*b for a, b in zip(weights, v, strict=True)), uid, y) for uid, y, v in tail)
    # N // 10 equals (N // 5) // 2, including incomplete deciles.
    return item["pilot"] + sum(y for _, _, y in ranked[:item["budget"] - item["budget"]//2])


def paired(families, reference):
    """Percentage-point contrasts. Repeated evaluations share reviews and proposal chains."""
    cells = [[100*(x - group[reference]) for x in group["g4"]] for group in families.values()]
    by_family = dict(zip(families, map(mean, cells), strict=True))
    by_chain = [mean(c) for c in zip(*cells, strict=True)]
    point = mean(by_chain)
    sf = stdev(by_family.values()) / sqrt(len(by_family))
    sc = stdev(by_chain) / sqrt(len(by_chain))
    se = hypot(sf, sc)
    return dict(pp=float(point), family_se=sf, chain_se=sc, se=se,
                descriptive_ci95=[float(point)-T95*se, float(point)+T95*se],
                wins=sum(v > 0 for v in by_family.values()), losses=sum(v < 0 for v in by_family.values()),
                ties=sum(v == 0 for v in by_family.values()), by_chain_pp=list(map(float, by_chain)),
                by_family_pp={k: float(v) for k, v in by_family.items()})


def summarize(rows, summary):
    families = defaultdict(list)
    for row in rows:
        families[row["family"]].append(row)
    estimates = {}
    for group, items in sorted(families.items()):
        estimates[group] = {k: mean(Fraction(r[k], r["target"]) for r in items) for k in METHODS}
    macro = {k: mean(f[k] for f in estimates.values()) for k in METHODS}
    macro["iterative_minus_fixed"] = macro["iterative"] - macro["fixed"]
    matches(dict(complete=len(rows), coverage=1., families=len(families), reviews=len(rows),
                 family_means=estimates, macro=macro), summary, "Reference summary")
    for group, items in families.items():
        estimates[group]["g4"] = [mean(Fraction(r["g4"][c], r["target"]) for r in items) for c in CHAINS]
    missed = {k: sum(r["target"]-r[k] for r in rows) for k in METHODS}
    missed["g4_by_chain"] = [sum(r["target"]-r["g4"][c] for r in rows) for c in CHAINS]
    missed["g4_mean"] = mean(missed["g4_by_chain"])
    macro["g4"] = mean(mean(g["g4"]) for g in estimates.values())
    return dict(reviews=len(rows), families=len(families), targets=sum(r["target"] for r in rows),
                reads=sum(r["budget"] for r in rows), warm=sum(r["warm"] for r in rows),
                recall={k: float(v) for k, v in macro.items()}, missed=missed,
                g4_minus={k: paired(estimates, k) for k in METHODS})


def audit(base=BASE):
    doc, reviews, digests = inputs(base)
    records = {r["review"]: r for r in doc["results"]}
    check(len(records) == len(doc["results"]) and records.keys() == reviews.keys(), "Review set mismatch")
    choices = [r for r in load((base / "decisions.json").read_bytes())
               if r["generation"] == 4 and r["arm"] == "feedback"]
    policies = {r["chain"]: r["active"] for r in choices}
    check(len(choices) == len(CHAINS) and set(policies) == set(CHAINS), "Missing G4 policy")
    expected = {}
    with (base / "recall.csv").open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if (r["gen"], r["arm"], r["kind"]) == ("4", "feedback", "active"):
                key = r["review"], int(r["chain"])
                check(key not in expected, "Repeated G4 cell")
                expected[key] = r
    rows = []
    for name, info in sorted(reviews.items()):
        raw = (base / "rankings" / (name + ".csv")).read_bytes()
        check(sha256(raw).hexdigest() == digests[name], "Ranking digest")
        row, tail = verify_review(records[name], info, raw)
        row["g4"] = {}
        for c in CHAINS:
            hits = g4_hits(row, tail, policies[c])
            target = expected.pop((name, c), None)
            check(target and target["family"] == row["family"], "Missing G4 cell")
            check(all(int(target[k]) == row[k] for k in ("budget", "pilot", "target"))
                  and int(target["hits"]) == hits and int(target["missed"]) == row["target"]-hits, "G4 mismatch")
            row["g4"][c] = hits
        rows.append(row)
    check(not expected, "Unexpected G4 rows")
    result = summarize(rows, doc["summary"])
    published = load((base / "results.json").read_bytes())
    matches(100 * result["recall"]["g4"], published["trajectories"]["active"]["feedback"][4]["pp"], "G4 macro")
    check((result["targets"], result["reads"]) == (published["total"], published["budget"]), "Study totals")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=BASE)
    print(json.dumps(audit(parser.parse_args().directory), indent=2, sort_keys=True, allow_nan=False))
