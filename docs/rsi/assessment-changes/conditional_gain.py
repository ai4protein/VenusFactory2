"""Decompose the paired adaptation gain and recheck intervals from monthly totals."""
import csv
import io
import sys

import numpy as np

import editions as e
from editions import HERE, need
import crossed_intervals as ci
import evaluation_gate as gate
import monthly
import observation_response as response
import public_scores
import recompute_intervals as other
import target_changes


COUNTERS = ("position", "uniform")
PARTS = ("without_outcomes", "observed_advantage")
COMPARISONS = (("level", None), ("G5-G1", ("paired", 1)), ("G5-G3", ("paired", 3)),
               ("vs-displaced", ("displaced", 5)), ("vs-withheld", ("withheld", 5)))
FILES = ("response_cells.csv", "response_means.csv", "response_gains.csv")
COLUMNS = ("month", "history", "C", "D", *COUNTERS)
MEANS = ("history", "weights", "C", "D", "A", "average_loss", *PARTS, "sensitive", "mean_span",
         "changed", "bit1", "bit2", "bit3", "bit4")
GAINS = ("contrast", "weights", "component", "estimate", "lower95", "upper95", "positive_blocks")
PROOF = HERE / "conditional.lock"
MONTHS = range(monthly.MONTHS)
BLOCKS = range(monthly.WRITERS)


def cells(scores, labels, periods):
    """Only sums of the four losses per month and writing opportunity leave the archive."""
    need(len(scores) == len(labels) == len(periods) == 230)
    result = [{case:[0]*4 for case in response.CASES} for _ in MONTHS]
    for row, y, month in zip(scores, labels, periods, strict=True):
        need(e.integer(y, 0, 1) and e.integer(month, 0, 21))
        for case, probabilities in zip(response.CASES, row, strict=True):
            need(len(probabilities) == 4 and all(e.integer(p, 10, 990) for p in probabilities))
            for j, p in enumerate(probabilities):
                error = (p-1000*y)**2
                need(error == p*p+y*(1000000-2000*p))
                result[month][case][j] += error
    return export(result)


def export(data):
    return public_scores.csv_bytes(COLUMNS, [(i, k, *data[i][k]) for i in MONTHS for k in response.CASES])


def parse(raw, primary):
    reader = csv.DictReader(io.StringIO(raw.decode("ascii"), newline=""))
    need(tuple(reader.fieldnames) == COLUMNS)
    data = [{} for _ in MONTHS]
    expected = ((m, k) for m in MONTHS for k in response.CASES)
    for (i, key), row in zip(expected, reader, strict=True):
        need((str(i), key) == (row["month"], row["history"]))
        record = primary[str(i)][key]
        values = [int(row[name]) for name in COLUMNS[2:]]
        need(values[:2] == [record["C"], record["D"]])
        need(all(100*record["n"] <= v <= 980100*record["n"] for v in values))
        for loss in values[2:]:
            need((values[0]-loss)+(loss-values[1]) == record["A"])
        data[i][key] = values
    need(export(data) == raw)
    return data


def means(data, counts):
    response.validate(counts, 230)
    totals = {g:[0]*4 for g in response.GROUPS}
    for table in data:
        for case, values in table.items():
            bucket = totals[response.arm(case)]
            for j, v in enumerate(values):
                bucket[j] += v
    rows = []
    for key, values in sorted(totals.items()):
        nums = counts[key]
        n = nums["n"]
        c, d = values[:2]
        for name, blind in zip(COUNTERS, values[2:], strict=True):
            if nums[name] == 0:
                need(blind == d)
            effects = [v/(n*ci.UNIT) for v in (c, d, c-d, blind, c-blind, blind-d)]
            rates = [nums["variable"]/n, nums["span"]/(n*1000), nums[name]/n,
                     *(nums[f"bit{i}"]/n for i in range(1, 5))]
            rows.append([key, name, *public_scores.stable(effects+rates)])
    return public_scores.csv_bytes(MEANS, rows)


def differences(table, b):
    def parts(arm, g):
        c, d, p, u = table[monthly.item(b, arm, g)]
        return [c-p, p-d, c-u, u-d]
    target = parts("paired", 5)
    results = []
    for _, ref in COMPARISONS:
        baseline = parts(*ref) if ref is not None else [0]*4
        results.extend(u-v for u, v in zip(target, baseline, strict=True))
    return results


def verify_effects(table, b):
    """Expand the comparisons using each independently identified program pair."""
    answer = []
    last = table[other.history(b, "paired", 5)]
    for _, ref in COMPARISONS:
        old = table[other.history(b, *ref)] if ref else (0, 0, 0, 0)
        a, d, x, y = [v-w for v, w in zip(last, old, strict=True)]
        for delta in (x, y):
            first = a-delta
            answer.extend([first, (a-d)-first])
    return answer


def gains(data, sizes, draws):
    keys = [(k, m, f) for k, _ in COMPARISONS for m in COUNTERS for f in PARTS]
    cube = np.array([[differences(table, b) for table in data] for b in BLOCKS], dtype=np.int64)
    second = np.array([[verify_effects(table, b) for table in data] for b in BLOCKS], dtype=np.int64)
    need(cube.shape == (12, 22, 20) and np.array_equal(cube, second))
    need(len(sizes) == 22 and sum(sizes) == 230 and min(sizes) > 0 and draws >= 2)
    n = np.array(sizes, dtype=np.int64)
    a = ci.resample(cube, n, np.ones(len(keys), dtype=np.int64), draws=draws, circular=False)
    b = other.direct(second*10, n, draws, False)
    need(np.array_equal(a, b))
    rows = []
    for i, label in enumerate(keys):
        blocks = cube[:, :, i].sum(axis=1)
        point = int(blocks.sum())/(12*230*ci.UNIT)
        limits = ci.interval(a[:, i], 95)
        need(all(other.agree(u, v) for u, v in zip(limits, other.limits(b[:, i], False), strict=True)))
        rows.append([*label, *public_scores.stable([point, *limits]), int((blocks > 0).sum())])
    return public_scores.csv_bytes(GAINS, rows)


def table_from_archive(earlier, outcome):
    labels = e.document(gate.files()[2], outcome["ordered"])
    need(outcome == target_changes.outcome_details(earlier["replay"], labels))
    sealed = gate.certified(earlier["replay"])
    months = gate.released(sealed["observations"])[4]
    return cells(e.document(response.private(), earlier["averaged"]), labels, months)


def publish(statistics, inputs, action):
    need(action in ("--record", "--check", "--public"))
    create = action == "--record"
    if create:
        for path in (PROOF, *(HERE / f for f in FILES)):
            need(not path.exists() and not path.is_symlink(), "earlier decomposition")
    record = e.document(HERE / "statistics.lock", statistics)
    earlier = e.document(response.PROOF, inputs)
    need(earlier["scripts"] == response.methods())
    outcome = e.document(gate.REVEALED, record["outcomes"])
    need(outcome["replay"] == earlier["replay"])
    sealed = gate.certified(earlier["replay"])
    need(earlier["predictions"] == sealed["projection"]["sha256"])
    need(earlier["cases"] == 180 and earlier["manuscripts"] == 230 and earlier["vectors"] == 662400)
    sample = e.document(gate.INPUT, sealed["observations"])["sample"]
    primary = monthly.parse(e.read(HERE / "cells.csv", record["files"]["cells.csv"]))
    sizes = monthly.validate(primary, sample)
    if action == "--public":
        info = e.document(PROOF)
        need(info["statistics"] == statistics and info["response"] == inputs)
        raw = e.read(HERE / FILES[0], info["files"][FILES[0]])
    else:
        raw = table_from_archive(earlier, outcome)
    data = parse(raw, primary)
    tables = (raw, means(data, earlier["counts"]), gains(data, sizes, ci.DRAWS))
    report = dict(response=inputs, statistics=statistics, draws=ci.DRAWS, files={})
    for file, expected in zip(FILES, tables, strict=True):
        if create:
            e.put(HERE / file, expected)
        need(e.read(HERE / file) == expected)
        report["files"][file] = e.sha(expected)
    return gate.plan.save(PROOF, report, create)


if __name__ == "__main__":
    need(__debug__ and len(sys.argv) == 4)
    sys.addaudithook(e.offline)
    keys = [gate.plan.schedule.digest(k) for k in sys.argv[2:]]
    print("components", publish(*keys, sys.argv[1]))
