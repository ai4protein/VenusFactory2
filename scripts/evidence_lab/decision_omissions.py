"""Exploratory attribution to each error type, holding observed paths fixed."""
from __future__ import annotations

import argparse
from pathlib import Path

from . import score_decisions as score

exp, credit, check = score.exp, score.credit, score.check
LABELS = ("false_reject", "false_accept", "false_rollback")


def omit(h, label):
    """Suppress its increment without changing the number of valid observations."""
    if h["mistake"] == label:
        return dict(h, feedback=dict(h["feedback"], gain=0.0))
    return h


def reconstruct(history, label):
    snapshots = {d: [credit.initial()] for d in exp.FOCUS}
    for g, years in enumerate(exp.SCHEDULE):
        for d in snapshots:
            batch = [omit(history[t, "learning"][g], label) for t in exp.series() if t[2] == d]
            snapshots[d].append(credit.update(snapshots[d][-1], batch, before=years[2]+1))
    return snapshots


def comparisons(items, vectors, scope, checkpoint):
    """Each contrast is recorded rule minus the rule omitting one source of feedback."""
    for label in LABELS:
        changed = [i for i in items if i["decision"] != i[label]]
        switches = [i for i in changed if score.shift(i["decision"], i[label])]
        yield dict(sample=scope, generation=checkpoint, omitted=label, evaluated=len(items),
                   valid=sum(i["decision"] != "failed" for i in items),
                   action_changes=len(changed), retention_changes=len(switches),
                   **score.paired(items, vectors, label))


def analyze(base):
    check((base / "locked.json").exists() and (base / "transfer/locked.json").exists(), "Missing locks")
    history, states, _ = exp.run(base)
    probes, _, _ = exp.run(base, transfer=True)
    check(reconstruct(history, None) == states, "Replay differs from the observed learning states")
    alternate = {key: reconstruct(history, key) for key in LABELS}
    live = exp.load(base)
    reserve = exp.load(base / "transfer", transfer=True, final=True)
    checks, trials, out = {}, [], []

    def evaluate(h, d, version):
        row = {"slot": h["slot"], "decision": score.score_decision(h, states[d][version])}
        row.update({label: score.score_decision(h, path[d][version]) for label, path in alternate.items()})
        return row

    for g in range(1, 5):
        current = []
        for t in exp.series():
            h = history[t, "learning"][g-1]
            checks[h["slot"]] = score.components(live[t[:2]], h["feedback"]["year"], h)
            r = evaluate(h, t[2], g-1)
            check(r["decision"] == h["decision"], "Unexpected action")
            current.append(r)
        out.extend(comparisons(current, checks, "live", g))
        trials.extend(current)
    out.extend(comparisons(trials, checks, "live", "all"))
    for t in exp.series(True):
        trial = probes[t, "probe"][0]
        h = exp.evaluate(trial, reserve[t[:2]], credit.initial(), (2023, 2024, 2025))
        checks[h["slot"]] = score.components(reserve[t[:2]], 2025, h)
        probes[t, "probe"] = [h]
    for g in range(5):
        items = [evaluate(h, d, g) for (h,) in probes.values() for d in states]
        out.extend(comparisons(items, checks, "transfer", g))
    return out


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    cli.add_argument("--directory", type=Path, default=exp.BASE)
    args = cli.parse_args()
    out = score.stats.as_csv(analyze(args.directory))
    target = args.directory / "omissions.csv"
    if args.write:
        with target.open("x", encoding="utf8", newline="\n") as handle:
            handle.write(out)
    else:
        check(target.read_text(encoding="utf8") == out, "Changed omission results")
    print(out, end="")
