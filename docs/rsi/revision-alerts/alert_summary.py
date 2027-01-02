"""Create public tables from paired integer sums. No target-level data or web access."""
from __future__ import annotations

from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import csv
import io
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from source import AREA, SUBJECTS, require, sha, encoded
from study_runtime import editions as e
import alert_aggregate as metrics
import alert_contrasts as plan
import alert_evaluate as evaluation
import alert_protocol as protocol
import alert_intervals as stats
import alert_recompute as verify
import routing


POINTS = ("C", "D", "K", "A", "T", "J", "E", "F", "P", "M", "N", "U", "H", "V",
          "J_regret", "E_regret", "movement", "product", "square", "responsive",
          *("different_"+k for k in metrics.CHANGES), *("action_"+k for k in metrics.ACTIONS))
HISTORIES = (("shared", 1), *((a, g) for a in routing.ARMS for g in range(2, 6)))
INTERVALS = ("point", "low", "high", "circular_low", "circular_high", "blocks_better", "blocks_tied",
             "drop_block_low", "drop_block_high", "drop_month_low", "drop_month_high")
OUTPUT = ("trajectories.csv", "baselines.csv", "errors.csv", "transitions.csv", "comparisons.csv",
          "evidence.json")
LOCK = AREA/"statistics.lock"
FILES = ("alert_contrasts.py", "alert_intervals.py", "alert_recompute.py", "alert_summary.py",
         "test_alert_statistics.py", "test_alert_summary.py", "STATISTICS.md")


def decimal(v):
    return format(Decimal(str(v)).quantize(Decimal(".000000000001"), rounding=ROUND_HALF_UP), "f")


def rate(value, n):
    return decimal(Decimal(value)/n) if n else ""


def scale(k):
    if k == "movement":
        return 1000
    if k == "responsive" or k.startswith(("different_", "action_")):
        return 1
    return plan.UNITS


def as_csv(rows):
    require(rows and all(tuple(row) == tuple(rows[0]) for row in rows))
    target = io.StringIO(newline="")
    writer = csv.DictWriter(target, fieldnames=tuple(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return target.getvalue().encode("ascii")


def field_summary(field, totals, flips):
    forecasts, errors, transitions = [], [], []
    fixed = totals["fixed"]
    n = fixed["n"]
    require(n > 0)
    baselines = [dict(field=field, targets=n, events=fixed["events"], method=k,
                      loss=rate(fixed[k], n*plan.UNITS)) for k in metrics.FIXED[2:]]
    for arm, g in HISTORIES:
        keys = [routing.label(i, arm, g) for i in range(9)]
        pooled = Counter()
        for name in keys:
            pooled.update(totals[name])
        trials = pooled["n"]
        require(trials == n*9)
        head = dict(field=field, history=arm, generation=g, targets=n, blocks=9)
        forecasts.append(dict(**head, **{k: rate(pooled[k], scale(k)*trials) for k in POINTS}))
        for route in ("J", "E"):
            for error in (*metrics.ERRORS, "wrong_keep"):
                action = error.split("_")[1] if error.startswith("harm_") else "keep"
                alternative = error.split("_")[1] if error != "wrong_keep" else None
                kind = "worse" if error.startswith("harm_") else "better"
                count = pooled[f"{route}_{error}"]
                choices = pooled[f"{route}_{action}"]
                available = pooled[f"{route}_offered_{alternative}"] if alternative else ""
                possible = pooled[f"{route}_{kind}_{alternative}"] if alternative else ""
                amount = pooled[f"{route}_cost_{error}"]
                require(0 <= count <= choices <= trials)
                if route == "J" and alternative:
                    require(possible % 9 == 0 and available % 9 == 0)
                errors.append(dict(**head, procedure=route, error=error, action=action, actions=choices,
                                   opportunities=possible, offered=available, errors=count,
                                   action_rate=rate(choices, trials), per_target=rate(count, trials),
                                   if_chosen=rate(count, choices), excess=rate(amount, trials*plan.UNITS)))
    for old in (1, 3):
        pooled = Counter()
        for b in range(9):
            pooled.update(flips[b, old])
        trials = n*9
        for cell in metrics.SHIFTS:
            a, z = cell.split("_")
            transitions.append(dict(field=field, history="matched", previous=old, latest=5, before=a,
                                    after=z, transitions=pooled["n_"+cell], trials=trials,
                                    saving=rate(pooled["gain_"+cell], trials*plan.UNITS)))
    return forecasts, baselines, errors, transitions


def report(samples, draws=stats.N):
    estimates, resampling = stats.estimates(samples, draws)
    checked = verify.check(samples, estimates, resampling)
    tests = plan.contrasts()
    evidence = {}
    details = [[], [], [], []]
    contrasts = []
    for field in SUBJECTS:
        table, transitions = metrics.total(samples[field])
        for acc, items in zip(details, field_summary(field, table, transitions), strict=True):
            acc += items
        values = estimates[field]
        evidence[field] = plan.evidence(tests, table, values)
        for c in tests:
            one = values[c.name]
            row = {}
            for k in INTERVALS:
                row[k] = decimal(one[k]) if k in one and not k.startswith("blocks_") else one.get(k, "")
            passed = c.test(one["point"], one["low"])
            decline = ""
            if "_step_" in c.name:
                decline = int(one["point"] <= -plan.MARGIN and one["high"] < 0)
            contrasts.append(dict(field=field, contrast=c.name, family=c.family, criterion=c.rule,
                                  passed="" if passed is None else int(passed), decline=decline, **row))
    joint = {k: all(evidence[subject][k]["supported"] for subject in SUBJECTS)
             for k in evidence[SUBJECTS[0]]}
    summary = dict(subjects=evidence, joint=joint, contrasts_per_field=len(tests),
                   checked_endpoints=checked, resampling=resampling)
    payload = [as_csv(rows) for rows in [*details, contrasts]]+[encoded(summary)]
    return dict(zip(OUTPUT, payload, strict=True))


def samples(data):
    contents = data["statistics"]
    where = evaluation.paths()
    require(set(contents) == {p.name for p in where.values()})
    result = {}
    for field in SUBJECTS:
        files = [where[field, name] for name in ("months", "changes")]
        series = metrics.parse(field, *(e.read(p, contents[p.name]) for p in files))
        baseline = metrics.total(series)[0]["fixed"]
        require({k: baseline[k] for k in ("n", "events")} == data["totals"][field])
        require(230 <= baseline["n"] <= 480 and sum(t["fixed"]["n"] > 0 for t, _ in series) >= 24)
        result[field] = series
    return result


def run(token, create):
    sys.addaudithook(e.offline)
    outcomes = e.document(evaluation.SCORED, routing.digest(token))
    binding, limits, _ = evaluation.certified(outcomes["replay"])
    archive = samples(outcomes)
    for name, seq in archive.items():
        counts = {metrics.month(k): tab["fixed"]["n"] for k, (tab, _) in enumerate(seq) if tab["fixed"]["n"]}
        require(counts == limits[name]["months"])
    if create:
        for path in (LOCK, *(AREA/f for f in OUTPUT)):
            require(not path.exists() and not path.is_symlink())
    records = report(archive)
    for name, raw in records.items():
        if create:
            e.put(AREA/name, raw)
        require(e.read(AREA/name) == raw, "different statistical output")
    manifest = dict(outcomes=token, methods=e.ledger(AREA/f for f in FILES), design=binding["design"],
                    outputs={name: sha(data) for name, data in records.items()})
    print("statistics", protocol.save(LOCK, manifest, create))


if __name__ == "__main__":
    require(len(sys.argv) == 3 and sys.argv[1] in ("--record", "--check"))
    run(sys.argv[2], sys.argv[1] == "--record")
