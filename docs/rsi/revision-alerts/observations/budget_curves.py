"""Reproduce every learning curve and paired interval from monthly integer sums."""
import csv
import io
import sys

import numpy as np

import prefix_forecasts as forecasts
import prefix_totals as prefixes
from prefix_forecasts import HERE, AREA, e, main, protocol, totals, routing
from source import SUBJECTS, read, require, sha
import alert_intervals as bootstrap
import alert_summary as primary


RESULT = HERE/"curves.lock"
FILES = ("budgets.csv", "differences.csv")
MEASURES = ("D", "K", "A", "T")
REFERENCES = (("G1", "shared", 1), ("G3", "matched", 3),
              *((name, name, 5) for name in ("ordinary", "displaced", "withheld")))
SCALE = 10**6
POSITIVE = (1, 2, 3, 4, "mean")
CONTRASTS = tuple((k, m, ref) for k in POSITIVE for m in ("A", "T", "D") for ref in REFERENCES)


def divisor(k):
    return 4 if k == "mean" else 1


def levels(whole, shorter):
    """Add one- to three-observation loss sums to a single primary cell."""
    require(whole["n"] == shorter["n"])
    c = whole["C"]
    cells = {0: dict(D=c, K=c, A=0, T=0)}
    for k in POSITIVE[:-1]:
        d, blind = (whole[m] if k == 4 else shorter[f"{m}{k}"] for m in ("D", "K"))
        cells[k] = dict(D=d, K=blind, A=c-d, T=blind-d)
    require(all(cells[4][m] == whole[m] for m in MEASURES))
    cells["mean"] = {m: sum(cells[k][m] for k in range(1, 5)) for m in MEASURES}
    return cells


def changes(table, b):
    later = table[routing.label(b, "matched", 5)]
    return [(1 if m != "D" else -1)*(later[k][m]-table[routing.label(b, arm, g)][k][m])
            for k, m, (_, arm, g) in CONTRASTS]


def build(field, regular, intermediate):
    sizes = np.array([table["fixed"]["n"] for table, _ in regular], dtype=np.int64)
    require(len(sizes) == bootstrap.MONTHS and np.all((0 <= sizes) & (sizes <= 16)) and sizes.sum() > 0)
    months = [{name: levels(table[name], part[name]) for name in totals.CASES}
              for (table, _), part in zip(regular, intermediate, strict=True)]
    deltas = np.array([[changes(t, b) for t in months] for b in range(bootstrap.BLOCKS)], dtype=np.int64)
    require(deltas.shape == (9, 30, 75))
    # In integer units the comparison across budgets must sum exactly.
    require(np.array_equal(deltas[:, :, -15:], deltas[:, :, :-15].reshape(9, 30, 4, 15).sum(axis=2)))
    rows = []
    n = int(sizes.sum())
    for arm, g in primary.HISTORIES:
        names = [routing.label(b, arm, g) for b in range(bootstrap.BLOCKS)]
        for k in (0, *POSITIVE):
            sums = {m: sum(t[h][k][m] for t in months for h in names) for m in MEASURES}
            values = {m: primary.rate(sums[m], n*len(names)*SCALE*divisor(k)) for m in MEASURES}
            rows.append(dict(field=field, history=arm, generation=g, observations=k,
                             targets=n, blocks=len(names), **values))
    return rows, (sizes, deltas)


def contrasts(matrices, comparisons, count):
    """Resample the same writers and months at every budget and in both fields."""
    earlier = list(csv.DictReader(io.StringIO(comparisons.decode("ascii"), newline="")))
    existing = {(r["field"], r["contrast"]): r for r in earlier}
    require(len(existing) == len(earlier))
    scales = np.asarray([SCALE*divisor(k) for k, _, _ in CONTRASTS], dtype=np.float64)
    authors, calendar, omitted = bootstrap.draws(count, False, matrices)
    rows, links = [], 0
    for field in SUBJECTS:
        sizes, values = matrices[field]
        means = values.sum(axis=(0, 1))/(bootstrap.BLOCKS*sizes.sum()*scales)
        ends = bootstrap.resample(authors, calendar, matrices[field], scales)
        for j, (k, m, (name, _, _)) in enumerate(CONTRASTS):
            record = dict(point=primary.decimal(float(means[j])), low=primary.decimal(float(ends[0, j])),
                          high=primary.decimal(float(ends[1, j])))
            if k == 4:
                prior = existing[field, f"{m}_G5_{name}"]
                require(all(prior[key] == record[key] for key in record), "four-observation estimate changed")
                links += 1
            rows.append(dict(field=field, observations=k, metric=m, reference=name, **record))
    require(len(rows) == 150 and links == 30)
    return rows, dict(draws=count, omitted=omitted, primary_pairs=links)


def report(regular, intermediate, earlier, count=bootstrap.N):
    curves, data = [], {}
    for field in SUBJECTS:
        rows, data[field] = build(field, regular[field], intermediate[field])
        curves.extend(rows)
    require(len(curves) == 204)
    deltas, checks = contrasts(data, earlier, count)
    return {FILES[0]: primary.as_csv(curves), FILES[1]: primary.as_csv(deltas)}, checks


def load(counts, statistics):
    data = read(forecasts.COUNTS, routing.digest(counts))
    lock = read(primary.LOCK, routing.digest(statistics))
    require(lock["outcomes"] == data["outcomes"])
    require(lock["methods"] == e.ledger(AREA/k for k in primary.FILES))
    outcome = read(main.SCORED, data["outcomes"])
    prefix = read(forecasts.SEALED, data["prefix"])
    require(prefix["methods"] == forecasts.methods() and prefix["replay"] == outcome["replay"])
    binding, limits, proof = main.certified(outcome["replay"])
    require(prefix["targets"] == binding["targets"] and lock["design"] == binding["design"])
    require(prefix["histories"] == 153*sum(prefix["targets"].values()))
    require(prefix["patterns"] == prefix["histories"]*31)
    routing.digest(prefix["digest"])
    regular = primary.samples(outcome)
    intermediate = {}
    require(set(data["files"]) == {prefixes.location(f).name for f in SUBJECTS})
    for f in SUBJECTS:
        require(outcome["totals"][f]["n"] == proof["by_field"][f]["targets"] == limits[f]["targets"])
        file = prefixes.location(f)
        intermediate[f] = prefixes.parse(f, e.read(file, data["files"][file.name]), regular[f])
    comparisons = e.read(AREA/"comparisons.csv", lock["outputs"]["comparisons.csv"])
    return regular, intermediate, comparisons


def run(counts, statistics, create):
    sys.addaudithook(e.offline)
    if create:
        for file in (RESULT, *(HERE/f for f in FILES)):
            require(not file.exists() and not file.is_symlink())
    outputs, audit = report(*load(counts, statistics))
    for name, raw in outputs.items():
        if create:
            e.put(HERE/name, raw)
        require(e.read(HERE/name) == raw)
    result = dict(counts=counts, statistics=statistics, resampling=audit,
                  files={k: sha(v) for k, v in outputs.items()})
    return protocol.save(RESULT, result, create)


if __name__ == "__main__":
    mode, counts, statistics = sys.argv[1:]
    require(__debug__ and mode in ("--check", "--record"))
    print("curves", run(counts, statistics, mode == "--record"))
