"""Paired comparisons of all predeclared contrasts, retaining crossed sampling units."""
import csv
from fractions import Fraction
from io import StringIO
import sys

import numpy as np

from availability import HERE, document, need, pack, put, read, sha
from access_actions import report
from access_score import INDEX, METRICS, SCALE

SEEDS = dict(supplements=290041, text=290042)
FAMILIES = ("learning", "decisions", "procedure")
REPEATS = 50_000
ARMS = ("paired", "displaced", "withheld")
FIELDS = ("task", "family", "metric", "reference", "criterion", "estimate", "lo", "hi", "positive_blocks",
          "omit_low", "omit_high", "own_free_n", "own_free", "both_free_n", "both_free", "passed")
MEANS = HERE/"means.csv"
CONTRASTS = HERE/"comparisons.csv"
SUMMARY = HERE/"statistics.json"
LOCK = HERE/"statistics.lock"


def load(raw, groups):
    csvdata = csv.DictReader(StringIO(raw.decode("ascii")))
    need(csvdata.fieldnames == list(INDEX+METRICS))
    cube = {field: np.zeros((3, 5, 12, groups), dtype=np.int64) for field in METRICS}
    status, seen = {}, set()
    for row in csvdata:
        need(len(row) == len(csvdata.fieldnames))
        arm, gen = ARMS.index(row["arm"]), int(row["generation"])-1
        block, journal = int(row["block"]), int(row["journal"])
        pair = int(row["own"]), int(row["previous"])
        pos = arm, gen, block, journal
        need(pos not in seen and 0 <= gen < 5 and 0 <= block < 12 and 0 <= journal < groups)
        need(set(pair) <= {0, 1} and status.setdefault(journal, pair) == pair)
        seen.add(pos)
        for key, dest in cube.items():
            value = int(row[key])
            need((-SCALE if key == "A" else 0) <= value <= SCALE)
            dest[pos] = value
    need(len(seen) == groups*180)
    for dest in cube.values():
        need(np.all(dest[:, 0] == dest[0, 0]))
    need(np.array_equal(cube["C"]-cube["D"], cube["A"]))
    need(np.array_equal(cube["J"]-cube["J_best"], cube["J_regret"]))
    need(np.array_equal(cube["E"][:, 0], cube["D"][:, 0]))
    for key in ("B", "K", "basic", "rich", "binned", "pooled", "J_keep", "J_prefix", "J_best"):
        need(np.all(cube[key] == cube[key][0, 0, 0]))
    return cube, np.array([status[k] for k in range(groups)], dtype=bool)


def differences(cube):
    """Every comparison is oriented towards an improvement. Exact integers in ten times cell units."""
    result, matrices = [], []

    def record(metric, versus, condition, matrix, weight=10):
        family = "learning" if metric in ("A", "D", "C") else "decisions" if metric == "J" else "procedure"
        result.append((family, metric, versus, condition))
        matrices.append(matrix*weight)

    for metric in ("A", "D", "J"):
        data = cube[metric] if metric == "A" else -cube[metric]
        series = data[0]
        record(metric, "G1", "gain", series[-1]-series[0])
        for i in (1, 2):
            record(metric, ARMS[i], "gain", series[-1]-data[i, -1])
        record(metric, "slope", "positive", 2*(series[4]-series[0])+series[3]-series[1], 1)
        record(metric, "G3", "positive", series[4]-series[2])
        for t in range(1, 5):
            record(metric, f"G{t+1}-G{t}", "noninferior", series[t]-series[t-1])
    record("C", "G1", "noninferior", cube["C"][0, 0]-cube["C"][0, 4])
    e = cube["E"][0, 4]
    record("E", "G1", "gain", cube["E"][0, 0]-e)
    record("E", "G3", "gain", cube["E"][0, 2]-e)
    for i in (1, 2):
        record("E", ARMS[i], "gain", cube["E"][i, 4]-e)
    for field in ("F", "P", "D", "K", "B"):
        record("E", field, "gain", cube[field][0, 4]-e)
    need(len(set(result)) == len(result) == 37)
    return result, np.array(matrices, dtype=np.int64)


def histograms(draws, width):
    n = len(draws)
    return np.bincount((draws+np.arange(n)[:, None]*width).ravel(),
                       minlength=n*width).reshape(n, width).astype(np.float64)


def resample(matrices, seed, n=REPEATS):
    """Integer-valued products below 2**53. Draw whole blocks and journals independently."""
    count, blocks, length = matrices.shape
    need(blocks == 12 and 0 < length <= 10000 and n > 0)
    need(int(np.abs(matrices).max())*length*blocks < 2**52)
    rng = np.random.Generator(np.random.PCG64(seed))
    rows = rng.integers(blocks, size=(n, blocks), dtype=np.int64)
    left = histograms(rows, blocks)
    all_draws = np.empty((n, count), dtype=np.int64)
    scores = np.ascontiguousarray(matrices.reshape(count, -1).T, dtype=np.float64)
    for i in range(0, n, 512):
        end = min(i+512, n)
        cols = rng.integers(length, size=(end-i, length), dtype=np.int64)
        weights = left[i:end, :, None]*histograms(cols, length)[:, None, :]
        temp = weights.reshape(end-i, -1) @ scores
        need(np.array_equal(temp, np.rint(temp)))
        all_draws[i:end] = temp
    return all_draws


def percentile40(sorted_values, q):
    """Exact numerator of the q/40 quantile, with denominator 40."""
    j, r = divmod((len(sorted_values)-1)*q, 40)
    return (40-r)*int(sorted_values[j])+r*int(sorted_values[min(j+1, len(sorted_values)-1)])


def value(num, den):
    return format(float(Fraction(int(num), int(den))), ".12f")


def meets(code, point, lower, denom):
    if code == "gain":
        return 500*point >= denom and lower > 0
    if code == "positive":
        return lower > 0
    need(code == "noninferior")
    return 500*lower > -40*denom


def calculate(name, cube, overlap, n=REPEATS):
    fields, matrices = differences(cube)
    groups = len(overlap)
    total = SCALE*10*12*groups
    samples = resample(matrices, SEEDS[name], n)
    entries = []
    passed = {f: [] for f in FAMILIES}
    details = {}
    for i, (family, metric, reference, criterion) in enumerate(fields):
        mat = matrices[i]
        block_totals = mat.sum(axis=1)
        point = int(block_totals.sum())
        positive = int(np.count_nonzero(block_totals > 0))
        loo = [point-int(sumrow) for sumrow in block_totals]
        draws = samples[:, i].copy()
        draws.sort()
        a = percentile40(draws, 1)
        b = percentile40(draws, 39)
        valid = meets(criterion, point, a, total)
        passed[family].append(valid)
        filtered, subsets = [], []
        for mask in (~overlap[:, 0], ~overlap.any(axis=1)):
            left = int(mask.sum())
            subtotal = int(mat[:, mask].sum())
            filtered.extend((left, value(subtotal, 10*SCALE*12*left) if left else None))
            subsets.append([left, subtotal])
        tag = metric+"_"+reference
        need(tag not in details)
        details[tag] = dict(total=point, by_block=block_totals.tolist(), leave_one_out=loo,
                            percentile_numerators=[a, b], retained=subsets,
                            draws=sha(samples[:, i].astype("<i8").tobytes()))
        omit = SCALE*10*11*groups
        entries.append((name, family, metric, reference, criterion, value(point, total), value(a, 40*total),
                        value(b, 40*total), positive, value(min(loo), omit), value(max(loo), omit),
                        *filtered, int(valid)))
    outcomes = {f: dict(required=len(m), met=sum(m), passed=all(m)) for f, m in passed.items()}
    need([outcomes[k]["required"] for k in FAMILIES] == [19, 9, 9])
    results = dict(groups=groups, blocks=12, scale=SCALE, denominator=total, quantile_factor=40,
                   samples=n, seed=SEEDS[name], contrasts=details, families=outcomes)
    return entries, results


def means(task, cube):
    units = SCALE*cube["D"].shape[-1]*12
    return [[task, arm, g+1, *(value(cube[k][a, g].sum(), units) for k in METRICS)]
            for a, arm in enumerate(ARMS) for g in range(5)]


def run(args):
    need(len(args) == 2 and args[0] in ("--record", "--check"))
    create = args[0] == "--record"
    measurement = document(HERE/"measurements.lock", args[1])
    if create:
        need(not any(f.exists() for f in (MEANS, CONTRASTS, SUMMARY, LOCK)))
    summaries, contrasts, results = [], [], {}
    for name in SEEDS:
        info = measurement["tasks"][name]
        data, overlap = load(read(HERE/f"cells_{name}.csv", info["files"]["cells"]), info["summary"]["positions"])
        summaries.extend(means(name, data))
        rows, details = calculate(name, data, overlap)
        contrasts += rows
        results[name] = details
        print(name, details["families"], flush=True)
    overall = {k: all(z["families"][k]["passed"] for z in results.values()) for k in FAMILIES}
    saved = {MEANS.name: put(MEANS, report(("task", "arm", "generation", *METRICS), summaries), create),
             CONTRASTS.name: put(CONTRASTS, report(FIELDS, contrasts), create),
             SUMMARY.name: put(SUMMARY, pack(dict(tasks=results, joint=overall)), create)}
    print("statistics", put(LOCK, pack(dict(measured=args[1], results=saved)), create))


if __name__ == "__main__":
    run(sys.argv[1:])
