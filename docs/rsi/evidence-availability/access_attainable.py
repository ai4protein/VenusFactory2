"""Freeze the joint-label limits before any assessment flag is released."""
import sys

import numpy as np

from availability import HERE, need, pack, put, read, sha
from access_actions import report
import access_statistics as stats
import verify_attainable as peer

LOCK = HERE/"attainable.lock"
TABLE = HERE/"attainable.csv"
SUMMARY = HERE/"attainable.json"
SOURCES = ("ATTAINABLE.md", "access_attainable.py", "verify_attainable.py", "check_attainable.py",
           "practice_attainable.py", "test_attainable.py", "access_statistics.py", "verify_access_statistics.py")
FIELDS = ("task", "family", "metric", "reference", "criterion", "minimum", "maximum",
          "lower_endpoint_ceiling", "ruled_out_by_point", "ruled_out_by_endpoint", "ruled_out")
KEYS = ("C", "D", "A", "J", "E", "F", "P", "K", "B")


def polynomial(probabilities, multiplier=4):
    need(len(probabilities) == 4 and all(type(x) is int and 10 <= x <= 990 for x in probabilities))
    return np.array([sum(p*p for p in probabilities),
                     *(1_000_000-2000*p for p in probabilities)], dtype=np.int64)*multiplier


def chosen(step):
    return step[5][step[4]]


def coefficients(stream):
    all_rows = []
    for source, journal in stream:
        need(journal["index"] == len(all_rows))
        tensors = {k: np.empty((3, 5, 12, 5), dtype=np.int64) for k in KEYS}
        seen = set()
        fixed = polynomial(journal["reference"]["fixed_update"])
        fitted = polynomial(journal["reference"]["fitted_update"])
        for row in journal["results"]:
            index = stats.ARMS.index(row["arm"]), row["generation"]-1, row["block"]
            need(index not in seen and 0 <= index[1] < 5 and 0 <= index[2] < 12)
            seen.add(index)
            c, d = polynomial(row["cold"]), polynomial(row["direct"])
            review = row["common"]
            need(len(review) == len(source["known"]) == 4)
            j = polynomial(chosen(review[-1]), 1)
            for step, flag in zip(review[:3], source["known"][1:], strict=True):
                number, = chosen(step)
                j[0] += 4*(number-1000*flag)**2
            results = [c, d, c-d, j, *(polynomial(chosen(row[k][-1])) for k in ("active", "frozen", "empirical")),
                       fixed, fitted]
            for k, value in zip(KEYS, results, strict=True):
                tensors[k][index] = value
        need(len(seen) == 180)
        all_rows.append(tensors)
    return stats.differences({k: np.stack([one[k] for one in all_rows], axis=3) for k in KEYS})


def point_bounds(data):
    combined = data.sum(axis=1)
    base = combined[..., 0].sum(axis=-1)
    terms = combined[..., 1:]
    lo = base+np.minimum(0, terms).sum(axis=(1, 2))
    hi = base+np.maximum(0, terms).sum(axis=(1, 2))
    return lo, hi


def maximum_draws(data, seed, repeats):
    count, blocks, journals, width = data.shape
    need(width == 5 and blocks == 12 and 0 < journals <= 10_000 and repeats >= 1)
    need(int(np.abs(data).sum(axis=3).max())*journals*blocks < 2**52)
    rng = np.random.Generator(np.random.PCG64(seed))
    weights = stats.histograms(rng.integers(blocks, size=(repeats, blocks), dtype=np.int64), blocks)
    draws = np.empty((repeats, count), dtype=np.int64)
    coeff = np.ascontiguousarray(data.transpose(1, 0, 2, 3).reshape(blocks, -1), dtype=np.float64)
    for i in range(0, repeats, 80):
        rows = weights[i:i+80]
        positions = rng.integers(journals, size=(len(rows), journals), dtype=np.int64)
        cols = stats.histograms(positions, journals)
        projected = (rows @ coeff).reshape(len(rows), count, journals, width)
        high = projected[..., 0]+np.maximum(0, projected[..., 1:]).sum(axis=3)
        totals = (high*cols[:, None, :]).sum(axis=2)
        need(np.array_equal(totals, np.rint(totals)))
        draws[i:i+80] = totals
    return draws


def evaluate(stream, seed, repeats):
    fields, coeff = coefficients(stream)
    # Expand coefficients only to compare against every entry of the independent table.
    basis = np.array([[1, i % 2, (i//2) % 2, (i//4) % 2, i//8] for i in range(16)], dtype=np.int64)
    digest = sha((coeff @ basis.T).astype("<i8").tobytes())
    low, high = point_bounds(coeff)
    draws = maximum_draws(coeff, seed, repeats)
    bounds = [stats.percentile40(np.sort(s), 1) for s in draws.T]
    return fields, coeff.shape[2], digest, low, high, bounds, draws


def summarize(name, result, repeats=stats.REPEATS):
    fields, size, fingerprint, low, high, ceilings, draws = result
    den = stats.SCALE*10*12*size
    need(draws.shape == (repeats, 37) and len(fields) == 37)
    contrasts, rows = {}, []
    excluded = dict.fromkeys(stats.FAMILIES, 0)
    for i, (family, metric, reference, criterion) in enumerate(fields):
        key = metric+"_"+reference
        a, b, q = int(low[i]), int(high[i]), int(ceilings[i])
        need(a <= b and key not in contrasts)
        point = criterion == "gain" and 500*b < den
        end = 500*q <= -40*den if criterion == "noninferior" else q <= 0
        blocked = point or end
        need(blocked != stats.meets(criterion, b, q, den))
        excluded[family] += int(blocked)
        contrasts[key] = dict(minimum=a, maximum=b, ceiling=q, ruled_out=blocked,
                              draws=sha(draws[:, i].astype("<i8").tobytes()))
        rows.append((name, family, metric, reference, criterion, stats.value(a, den), stats.value(b, den),
                     stats.value(q, 40*den), int(point), int(end), int(blocked)))
    return rows, dict(groups=size, denominator=den, quantile_factor=40, samples=repeats, seed=stats.SEEDS[name],
                      patterns=fingerprint, excluded=excluded, contrasts=contrasts)


def freeze(key, create):
    import access_assessment as study
    need(not study.Y.exists() and not study.RELEASED.exists())
    if create:
        need(not any(p.exists() for p in (LOCK, TABLE, SUMMARY)))
    sample, frozen = study.verified(key)
    sources = {name: sha(read(HERE/name)) for name in SOURCES}
    np.random.Generator(np.random.PCG64(0))
    sys.addaudithook(study.boundary([LOCK, TABLE, SUMMARY], study.archive.directory()))
    compute = evaluate if create else peer.evaluate
    rows, tasks = [], {}
    for name, seed in stats.SEEDS.items():
        stream = study.archive.stream(name, sample, frozen["records"])
        output, result = summarize(name, compute(stream, seed, stats.REPEATS))
        need(result["groups"] == len(sample["tasks"][name]))
        rows.extend(output)
        tasks[name] = result
        print("limits", name, result["excluded"], flush=True)
    lock = dict(verified=key, sources=sources, table=put(TABLE, report(FIELDS, rows), create),
                summary=put(SUMMARY, pack(tasks), create))
    return put(LOCK, pack(lock), create)


if __name__ == "__main__":
    need(len(sys.argv) == 3 and sys.argv[1] in ("--record", "--check"))
    print("attainable", freeze(sys.argv[2], sys.argv[1] == "--record"))
