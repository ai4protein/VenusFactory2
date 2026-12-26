"""Descriptive fixed-signal attribution following the 2007 evaluation."""
from collections import Counter
from math import isclose

from scripts.evidence_lab import evaluate_passage_transfer as experiment


def action(record, x, y):
    tried = x > record["rule"]["gate"]
    threshold = record["fitted"][1]
    return tried, tried and (threshold is None or x+y > threshold)


def partition(first, last, cases):
    total = Counter()
    for (x, y, z), n in cases.items():
        b1, c1 = action(first, x, y)
        b5, c5 = action(last, x, y)
        band = "positive" if x > 0 else "negative" if x < 0 else "zero"
        group = ("shared" if b1 and b5 else "new" if b5 else "dropped" if b1 else "neither")
        for key in (group, group+"_"+band):
            total[key+"_cases"] += n
            total[key+"_cost"] += n*((b1-b5)*y+(c1-c5)*z)
            total[key+"_trial_cost"] += n*(b1-b5)*y
            total[key+"_switched"] += n*(c1 != c5)
    return total


def audit():
    run, ix, base = experiment.run, experiment.ix, experiment.BASE
    experiment.validate()
    for name, digest in run.read(base/"evaluation.json").items():
        run.check(run.digest(base/name) == digest, "Changed result")
    data = run.read(base/"results.json")
    rows = run.read(base/"panel.json")["test"]
    paths = ix.trial._paths(run.earlier.collect(experiment.review.ROOT/"trial-learning")["histories"])
    by_topic = []
    for i, row in enumerate(rows):
        tests = experiment.experiment.ordered(row["pools"], paths[0], paths[2])
        total = Counter()
        for c in range(1, 7):
            change = Counter()
            for d, fit in enumerate(data["fitted"]):
                change.update(partition(fit[f"active-{c}-1"], fit[f"active-{c}-5"], tests[1-d]))
            groups = ("shared", "new", "dropped", "neither")
            cells = data["results"]["panels"]["active"]["xy"][c-1]
            expected = cells[5][i]-cells[1][i]
            observed = sum(change[k+"_cost"] for k in groups)/(200*78)
            run.check(isclose(expected, observed, abs_tol=1e-13), "Mismatch by path and topic")
            run.check(sum(change[k+"_cases"] for k in groups) == 78, "Missing trial")
            total.update(change)
        by_topic.append(total)
    pooled = Counter()
    for total in by_topic:
        pooled.update(total)
    denom = len(rows)*6*78
    return dict(opportunities=denom, counts_and_numerators=pooled, by_topic=by_topic,
                change_pp={k: v/(200*denom) for k, v in pooled.items() if k.endswith("_cost")})


if __name__ == "__main__":
    from contextlib import redirect_stdout
    import json
    import sys
    with redirect_stdout(sys.stderr):
        result = audit()
    print(json.dumps(result, indent=2, sort_keys=True))
