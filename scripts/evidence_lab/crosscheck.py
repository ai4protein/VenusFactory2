"""Independent replay of frozen literature metadata trials, using standard-library rational arithmetic.

Run from any checkout with Python 3.12+. No model or network is used.
Pass --trials PATH for additional validation of the two original researcher ZIPs.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "docs/rsi/evidence-lab"
SOURCE = ROOT / "src/agent/scientist/evidence_lab/data"
TOPICS = {"open_access": "open_access", "review_indexing": "review"}
START = {"partitions": ["field", "words", "colon", "question"],
         "prior": 24, "quantile": 0.5, "risk": 0, "threshold": 0}
YEARS = [[2019, 2020], [2021, 2022], [2023, 2024]]
TOL = 1e-12


def check(ok, message):
    if not ok:
        raise ValueError(message)


def compare(expected, observed, location):
    """Require exact keys and list order, with absolute tolerance only for floating-point results."""
    if isinstance(expected, dict):
        check(isinstance(observed, dict) and expected.keys() == observed.keys(), f"{location}: different keys")
        return max((compare(v, observed[k], f"{location}/{k}") for k, v in expected.items()), default=0)
    if isinstance(expected, list):
        check(isinstance(observed, list) and len(expected) == len(observed), f"{location}: different lengths")
        return max((compare(x, y, f"{location}/{i}") for i, (x, y) in enumerate(zip(expected, observed, strict=True))),
                   default=0)
    if isinstance(expected, float):
        check(type(observed) in (float, int), f"{location}: expected a number")
        error = abs(expected - observed)
        check(error <= TOL, f"{location}: expected {expected}, got {observed}")
        return error
    check(expected == observed, f"{location}: expected {expected}, got {observed}")
    return 0


def records(folder, years):
    raw = (folder / "records.csv").read_bytes().replace(b"\r\n", b"\n")
    digest = sha256(raw).hexdigest()
    check(digest == json.loads((folder / "provenance.json").read_bytes())["sha256"], "Source digest")
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf8"))))
    for row in rows:
        for col in ("year", "words", "colon", "question", "review", "open_access"):
            row[col] = int(row[col])
    check(Counter(r["year"] for r in rows) == {y: 300 for y in years}, f"{folder.name}: incomplete years")
    return rows, digest


def paired(sample, first, second):
    """Compute the centered cluster residual via within-cluster totals, at exact precision."""
    cluster_sum, sizes = defaultdict(Fraction), Counter()
    for r in sample:
        uid, journal = r["id"], r["journal"]
        cluster_sum[journal] += first[uid] - second[uid]
        sizes[journal] += 1
    n, k = len(sample), len(sizes)
    gain = sum(cluster_sum.values()) / n
    ss = sum((total - sizes[j] * gain) ** 2 for j, total in cluster_sum.items())
    return {"gain": float(gain), "se": math.sqrt(ss * k / ((k - 1) * n**2)), "n": n, "journals": k}


@dataclass
class Search:
    probabilities: dict
    losses: dict
    trace: dict


def search(rows, target, year, policy):
    train = [r for r in rows if r["year"] <= year - 2]
    cal = [r for r in rows if r["year"] == year - 1]
    test = [r for r in rows if r["year"] == year]
    cutoff = sorted(r["words"] for r in train)[round((len(train) - 1) * Fraction(str(policy["quantile"])))]
    overall = Fraction(sum(r[target] for r in train), len(train))
    smoothing = Fraction(str(policy["prior"]))

    def predict(partition, sample):
        names = partition.split("+") if partition else []

        def tag(r):
            return tuple(int(r[k] > cutoff) if k == "words" else r[k] for k in names)

        hits = Counter(tag(r) for r in train if r[target])
        total = Counter(tag(r) for r in train)
        p = {k: (hits[k] + smoothing * overall) / (n + smoothing) for k, n in total.items()}
        return {r["id"]: p.get(tag(r), overall) for r in sample}

    def squared(sample, predictions):
        return {r["id"]: (r[target] - predictions[r["id"]])**2 for r in sample}

    base = squared(cal, predict("", cal))
    winner, score = "", 0.0
    trials = []
    check(len(policy["partitions"]) == len(set(policy["partitions"])) == 4, "Invalid search budget")
    for partition in policy["partitions"]:
        check(set(partition.split("+")) <= {"words", "colon", "question", "field"}, "Unexpected input")
        result = paired(cal, base, squared(cal, predict(partition, cal)))
        value = result["gain"] - policy["risk"] * result["se"]
        trials.append({"features": partition, **result, "score": value})
        if value - score > TOL:
            winner, score = partition, value
    p = predict(winner, test)
    return Search(p, squared(test, p), {"train_n": len(train), "calibration_n": len(cal),
                                      "cutoff": cutoff, "trials": trials, "selected": winner or "constant"})


def mean_loss(rows, fit):
    return float(sum(fit.losses[r["id"]] for r in rows) / len(rows))


def evidence(rows, target, year, older, newer):
    sample = [r for r in rows if r["year"] == year]
    result = {
        "year": year, **paired(sample, older.losses, newer.losses),
        "reference_loss": mean_loss(sample, older), "candidate_loss": mean_loss(sample, newer),
        "reference_search": older.trace, "candidate_search": newer.trace,
    }
    detail = [{"id": r["id"], "label": r[target], "reference": float(older.probabilities[r["id"]]),
               "candidate": float(newer.probabilities[r["id"]])} for r in sample]
    return result, detail


def generations(series, rows, target):
    proposals = [r["response"]["program"] for r in series if r["step"] == "scientist"]
    states = [START]
    histories, predictions = [], []
    for i, (proposal, years) in enumerate(zip(proposals, YEARS, strict=True), 1):
        parent = states[-1]
        record = {"generation": i, "proposed": proposal, "parent": parent}
        pairs = {}
        for name, year in zip(("gate", "audit"), years, strict=True):
            ref = search(rows, target, year, parent)
            alt = search(rows, target, year, proposal)
            record[name], pairs[name] = evidence(rows, target, year, ref, alt)
        gate = record["gate"]
        passed = gate["gain"] > max(TOL, gate["se"] * parent["threshold"])
        decision = "reject" if not passed else "accept" if record["audit"]["gain"] > TOL else "reverse"
        states.append(proposal if decision == "accept" else parent)
        histories.append({**record, "active": states[-1], "decision": decision})
        predictions.append(pairs)
    return states, histories, predictions


def score(rows, target, policies, history):
    held = [r for r in rows if r["year"] == 2025]
    fits = [search(rows, target, 2025, p) for p in policies]
    stats = {}
    for g, chosen in enumerate(fits):
        for field in ["all", *sorted({r["field"] for r in held})]:
            subset = [r for r in held if field == "all" or r["field"] == field]
            delta = paired(subset, fits[max(0, g - 1)].losses, chosen.losses)
            stats[field, g] = {
                "brier": mean_loss(subset, chosen), **paired(subset, fits[0].losses, chosen.losses),
                "adjacent": delta["gain"], "adjacent_se": delta["se"],
            }
    discarded = {}
    for g, item in enumerate(history, 1):
        if item["decision"] != "accept":
            alternative = search(rows, target, 2025, item["proposed"])
            gain = paired(held, fits[g - 1].losses, alternative.losses)
            discarded[g] = {"decision": item["decision"], "gain_if_accepted": gain["gain"], "se": gain["se"]}
    return fits, stats, discarded


def table(path, keys):
    result = {}
    with path.open(encoding="utf8", newline="") as f:
        for row in csv.DictReader(f):
            index = tuple(row.pop(k) for k in keys)
            check(index not in result, f"Repeated row {index}")
            result[index] = {k: v if k == "decision" else int(v) if k in ("n", "journals") else float(v)
                             for k, v in row.items()}
    return result


def check_printed(report, history, final, run):
    for item in history:
        for phase in ("gate", "audit"):
            r = item[phase]
            line = (f"{phase.title()} in {r['year']} with {r['n']} articles. "
                    f"Paired Brier gain {r['gain']:+.6f}, clustered SE {r['se']:.6f}.")
            check(line in report, f"Missing or incorrect line: {line}")
    for r in final:
        line = f"|G{r['checkpoint']}|{r['candidate_loss']:.6f}|{r['gain']:+.6f}|{r['se']:.6f}|"
        check(line in report, f"Missing or incorrect row: {line}")
    summary = run["summary"]
    if run["topic"] == "open_access":
        check(final[0]["gain"] == final[1]["gain"] == 0 and final[2]["gain"] == final[3]["gain"],
              "Unexpected open access grouping")
        check(f"{final[2]['gain']:.7f}" in summary, "Open access gain in summary")
        check(f"{final[2]['se']:.7f}" in run["answer"]["limitation"], "Open access uncertainty")
    else:
        values = [f"{r['gain']:.5f}" for r in final[1:]]
        check(f"{values[0]}, {values[1]} and {values[2]}" in summary, "Review indexing gains in summary")


def verify_zip(path, series, rows, target, history, predictions, fits):
    errors = []
    n_pairs = 0
    final, holdout = [], {}
    for g, fit in enumerate(fits):
        result, holdout[f"G{g}"] = evidence(rows, target, 2025, fits[0], fit)
        final.append({"checkpoint": g, **result})

    with ZipFile(path) as z:
        check(len(set(z.namelist())) == len(z.namelist()), f"Duplicate member in {path.name}")
        for i, entry in enumerate(series):
            step = entry["step"]
            prefix = "" if step == "researcher" else f"history/{entry['id']}/"

            def read(name):
                return json.loads(z.read(prefix + name + ".json"))

            run = read("run")
            check(run["status"] == "complete" and all(
                run[k] == entry[k] for k in ("id", "parent_id", "step", "topic", "snapshot")
            ), f"Invalid run identity {prefix}")
            check(entry["response"] == read("response") == run["answer"], f"Response mismatch {prefix}")
            protocol = {"founder": START, "parent": entry["parent_id"], "probes": 4, "schedule": YEARS,
                        "snapshot": entry["snapshot"], "step": step, "topic": entry["topic"]}
            compare(protocol, read("protocol"), prefix + "protocol")
            logged = [{k: r[k] for k in h} for h, r in zip(history[:i], run["history"], strict=True)]
            errors.append(compare(history[:i], logged, prefix + "history"))
            if step == "agent":
                continue
            if step == "scientist":
                check(run["decision"] == history[i - 1]["decision"], f"Decision {i}")
                pairs = predictions[i - 1]
            else:
                pairs = holdout
                errors.append(compare(final, run["final"], "run/final"))
                errors.append(compare(final, read("evidence")["final"], "evidence/final"))
                check_printed(z.read("README.md").decode("utf8"), history, final, run)
            errors.append(compare(pairs, read("predictions"), prefix + "predictions"))
            n_pairs += sum(len(v) for v in pairs.values())
    return {"pairs": n_pairs, "max_abs_error": max(errors)}


def verify(trials=None):
    original, digest = records(SOURCE, range(2017, 2026))
    external, _ = records(REPORT / "external", range(2022, 2026))
    check(len({r["id"] for r in original + external}) == 3900, "Repeated identifier")
    expected, rejected = {}, {}
    result = {"gains": {}, "decisions": {}, "zip": {} if trials else "not checked"}
    for topic, target in TOPICS.items():
        series = json.loads((REPORT / f"{topic}.json").read_bytes())
        check([r["step"] for r in series] == ["agent", *(["scientist"] * 3), "researcher"], "Step order")
        parent = None
        for r in series:
            check(r["topic"] == topic and r["snapshot"] == digest and r["parent_id"] == parent,
                  f"Broken chain for {topic}")
            parent = r["id"]

        states, history, predictions = generations(series, original, target)
        result["decisions"][topic] = [h["decision"] for h in history]
        for cohort, rows in (("original", original), ("external", external)):
            fits, stats, discarded = score(rows, target, states, history)
            expected.update({(topic, cohort, field, str(g)): v for (field, g), v in stats.items()})
            rejected.update({(topic, cohort, str(g)): v for g, v in discarded.items()})
            result["gains"][f"{topic}/{cohort}"] = [stats["all", g]["gain"] for g in range(4)]
            if trials and cohort == "original":
                path = trials / topic / f"{parent}.zip"
                result["zip"][topic] = verify_zip(path, series, rows, target, history, predictions, fits)

    for name, keys, want in (("holdout", ("topic", "cohort", "field", "checkpoint"), expected),
                             ("discarded", ("topic", "cohort", "G"), rejected)):
        observed = table(REPORT / (name + ".csv"), keys)
        result[name] = {"rows": len(want), "max_abs_error": compare(want, observed, name)}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trials", type=Path, help="Original directory containing <topic>/<researcher-id>.zip")
    print(json.dumps(verify(parser.parse_args().trials), indent=2))
