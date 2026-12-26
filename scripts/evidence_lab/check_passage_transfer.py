"""Audit the ordered decision losses and intervals from the numeric panel.

Use the original ranking scores, archived donor identities and saved fitted
rules. Recalculate offer signals and policy losses without the transfer loop.
"""
from __future__ import annotations

from math import sqrt
from statistics import mean, variance

from scripts.evidence_lab import evaluate_passage_transfer as study


def observe(rule, x, y, z):
    tried = x > rule["gate"]
    use = study.ix.trial.ACT(rule, x, y) == "accept"
    return max(y, 0)+max(z, 0)-tried*y-use*z


def differences(pools, rules, suppliers):
    rows = []
    for group in (range(1, 4), range(4, 7)):
        offers = []
        for index in group:
            for (old, new), n in suppliers[index].items():
                signals = []
                for start in (0, 3, 6):
                    delta = 0
                    for i in range(1, 16):
                        values = [p[i]-p[0] for p in pools[start:start+3]]
                        delta += observe(rules[old], *values)-observe(rules[new], *values)
                    signals.append(round(delta/30))
                offers.extend([tuple(signals)]*n)
        if len(offers) != 39:
            raise ValueError("Incorrect supplier roster")
        rows.append(offers)
    return rows


def replay(record, events):
    rule = record["rule"]
    x_cut, xy_cut, permit = record["fitted"]
    totals = {m: 0 for m in ("continue", "mm", "x", "xy", "permit", "all")}
    for x, y, z in events:
        b = x > rule["gate"]
        first = max(0, -y) if b else max(0, y)
        second = max(0, -z) if b else max(0, z)
        totals["mm"] += observe(rule, x, y, z)
        totals["continue"] += first + second
        totals["permit"] += observe(rule, x, y, z) if permit else first+second
        totals["all"] += max(0, -y)+max(0, -z)
        for key, signal, threshold in (("x", x, x_cut), ("xy", x+y, xy_cut)):
            totals[key] += first+(max(z, 0) if threshold is not None and signal <= threshold else second)
    return totals


def check():
    study.validate()
    read, base = study.run.read, study.BASE
    files = read(base/"evaluation.json")
    for name in ("plan.json", "inventory.json", "panel.json", "results.json"):
        study.run.check(files[name] == study.run.digest(base/name), "Archive digest mismatch")
    data = read(base/"results.json")
    topics = read(base/"panel.json")
    histories = study.run.earlier.collect(study.review.ROOT/"trial-learning")["histories"]
    rules, _, suppliers = study.ix.trial._paths(histories)
    n = len(topics["test"])
    checked = 0
    errors = []
    generated = {}
    for split in ("train", "test"):
        for row in topics[split]:
            pairs = differences(row["pools"], rules, suppliers)
            fast = study.experiment.ordered(row["pools"], rules, suppliers)
            for events, counter in zip(pairs, fast, strict=True):
                if sorted(events) != sorted(counter.elements()):
                    raise ValueError("Inner decision gain differs")
                checked += len(events)
            if split == "test":
                generated[row["topic"]] = pairs
    table = data["results"]["panels"]
    for i, pairs in enumerate(generated.values()):
        for record in data["fitted"][0]:
            arm, c, g = record.split("-")
            outcomes = [replay(data["fitted"][k][record], pairs[1-k]) for k in (0, 1)]
            for key in outcomes[0]:
                observed = sum(out[key] for out in outcomes)/(78*200)
                errors.append(abs(observed-table[arm][key][int(c)-1][int(g)][i]))
    cells = len(errors)
    for label, (arm, method, g) in study.experiment.CONTROLS.items():
        ref = table[arm][method]
        main = table["active"]["xy"]
        values = [[ref[c][g][j]-main[c][5][j] for j in range(n)] for c in range(6)]
        estimate = mean(map(mean, values))
        radius = 4.5257162586536355*sqrt(variance(map(mean, values))/6+variance(map(mean, zip(*values)))/n)
        published = data["statistics"]["contrasts"][label]
        errors.extend(abs(x-y) for x, y in zip((estimate, estimate-radius, estimate+radius),
                                                [published["pp"], *published["adjusted"]], strict=True))
    print(dict(inner_offers=checked, cells=cells, intervals=len(study.experiment.CONTROLS),
               max_abs_error=max(errors)))
    if max(errors) > 1e-12:
        raise ValueError("Independent replay differs")


if __name__ == "__main__":
    check()
