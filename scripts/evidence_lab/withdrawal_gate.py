"""Secondary calibration of a trial threshold using recorded rule substitutions only."""
from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path
from statistics import fmean

from scripts.evidence_lab import withdrawal as trial

run = trial.run


def fit(rule, experiences):
    """Enumerate each behavior on observed first checks. Ties favor more trials."""
    def objective(threshold):
        candidate = dict(rule, gate=threshold)
        return sum(max(y, 0)-trial.trial(candidate, x)*y +
                   max(z, 0)-trial.retain(candidate, x, y)*z for x, y, z in experiences)
    thresholds = {-10001, *(x for x, _, _ in experiences)}
    value, gate = min((objective(t), t) for t in thresholds)
    return dict(gate=gate, slots=len(experiences), loss_sum_bp=value, candidates=len(thresholds))


def training(paths):
    learned = {}
    for c in run.CHAINS:
        history = []
        sequence = []
        for g in range(6):
            rule = run.dm.START
            if g:
                entry = paths[c, "record"][g-1]
                if not entry["error"]:
                    history.append(entry["upgrade"]["gains"])
                rule = entry["after"]["rule"]
            sequence.append(dict(original=rule, fitted=fit(rule, history)))
        learned[str(c)] = sequence
    return learned


def choices(entry):
    original = entry["original"]
    return dict(record=original, zero=dict(original, gate=0), learned=dict(original, gate=entry["fitted"]["gate"]))


def outcomes(gains, learned, comparison):
    topics = [trial.cases(group, range(18)) for group in gains]
    series, last = {}, {}
    for name in ("record", "zero", "learned"):
        series[name] = []
        for g in range(6):
            rules = [choices(path[g])[name] for path in learned.values()]
            records = [[trial.costs(rule, t) for t in topics] for rule in rules]
            if g == 5:
                last[name] = [[v["loss_pp"] for v in path] for path in records]
            group = [v for path in records for v in path]
            def total(key):
                return dict(sum((Counter(v[key]) for v in group), Counter()))
            row = dict(loss_pp=fmean(v["loss_pp"] for v in group),
                       final_pp=fmean(v["final_pp"] for v in group), counts=total("counts"),
                       losses_bp=total("losses_bp"))
            if name == "record":
                run.check(all(v == comparison[g][k] for k, v in row.items()), "Changed record")
            series[name].append(row)
    effects = {}
    for name in ("record", "zero"):
        diff = trial.score_memory._difference(last[name], last["learned"])
        value = trial.score_memory._estimate(diff)
        effects[name] = dict(pp=value["pp"], by_path=value["by_chain"],
                             leave_path=value["leave_chain"], leave_topic=value["leave_triple"])
    return dict(series=series, benefit_at_g5=effects)


def mechanism(histories):
    linked = [entry for path in histories.values() for entry in path if entry["slot"]]
    slots = {entry["slot"]: entry for entry in linked}
    result = {}
    record = [path for key, path in histories.items() if key.endswith("-record")]
    for label, rows in (("physical", list(slots.values())),
                        ("record", [v for path in record for v in path]),
                        ("available_before_g5", [v for path in record for v in path[:4]])):
        result[label] = dict(slots=len(rows), failed=sum(bool(v["error"]) for v in rows))
        rows = [r for r in rows if not r["error"]]
        for state in ("proposal", "after"):
            rules = [r[state]["rule"] for r in rows]
            result[label][state] = {k: dict(Counter(str(r[k]) for r in rules)) for k in ("gate", "carry")}
        result[label]["distinct_cutoffs"] = len({tuple(r["proposal"]["rule"]["cuts"]) for r in rows})
        for kind in ("upgrade", "anchor_check", "rank"):
            result[label][kind] = dict(actions=dict(Counter(r[kind]["action"] for r in rows)),
                                      errors=dict(Counter(r[kind]["action"] for r in rows
                                                          if r[kind]["cost"] > 0)))
    return result


def evaluate(base=trial.BASE, *, write=False):
    original = base.parent/"decision-memory"
    paths, _ = run.collect(original)
    records = run.read(original/"decisions.json")["histories"]
    learned = training(paths)
    data = run.read(base/"results.json")
    hashes = {p.name: run.inputs(p) for p in (base/"results.json", original/"decisions.json",
              Path(__file__), base/"gate.md")}
    result = dict(learned=learned, mechanism=mechanism(records), sha256=hashes)
    for k in trial.RATINGS:
        result[k] = outcomes(data[k]["gains"], learned, data[k]["summary"]["record"])
    run.verify(base/"gate.json", result, create=write)
    print("Verified pre-trial calibration")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    evaluate(write=cli.parse_args().write)
