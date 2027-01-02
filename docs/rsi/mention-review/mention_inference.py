"""Paired bootstrap of decision changes on two new article populations."""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
from acquire import digest, encoded, need
import mention_scores as s


N = 50000
SEED = 391701
FULL = 1000000
DELTA = 0.002
TARGETS = ("nD", "T", "nJ")
CONTROLS = s.ARMS[1:]
DATES = (("matched", 1), *((k, g) for k in s.ARMS for g in range(2, 6)))
LENGTHS = ("G2_G1", "G3_G2", "G4_G3", "G5_G4", "early", "late", "late_minus_early")
COORDINATES = (
    *((a, g, v) for a, g in DATES for v in TARGETS),
    *(("fixed", 0, ref) for ref in s.FIXED+s.COMMON),
    ("matched", 5, "M"), ("matched", 5, "H"),
    *(("saved", 0, v) for event in s.ERRORS+("wrong_keep",) for v in (event, "cost_"+event)),
)
INDEX = {k: i for i, k in enumerate(COORDINATES)}
need(len(INDEX) == len(COORDINATES) == 76)


def basis(fixed, programs):
    """One column per distinct quantity needed in any uncertainty calculation."""
    table = []
    for b in range(9):
        current = []
        for a, g in DATES:
            row = programs[s.name(b, a, g)]
            current.extend((-row["D"], row["T"], -row["J"]))
        current.extend(fixed[key] for key in s.FIXED+s.COMMON)
        first = programs[s.name(b, "matched", 1)]
        last = programs[s.name(b, "matched", 5)]
        current.extend((last["M"], last["H"]))
        for event in s.ERRORS+("wrong_keep",):
            current.append((first[event]-last[event])*FULL)
            current.append(first["cost_"+event]-last["cost_"+event])
        table.append(current)
    return table


def absorb(series, sizes):
    matrix = {c: np.empty((9, n, len(INDEX)), dtype=np.int64) for c, n in sizes.items()}
    position = {c: 0 for c in matrix}

    def supply():
        for corpus, i, period, match, fixed, programs in series:
            need(position[corpus] == i)
            position[corpus] += 1
            matrix[corpus][:, i, :] = basis(fixed, programs)
            yield corpus, i, period, match, fixed, programs

    grouped = s.summary(supply())
    need(position == sizes)
    need(set(matrix) == set(grouped) == {"nlm", "med"})
    for corpus, v in grouped.items():
        cube = matrix[corpus]
        need(v["n"] == sizes[corpus] and np.max(np.abs(cube)) <= FULL)
        need(np.array_equal(cube.sum(axis=1), basis(v["fixed"], v["rules"])))
    return grouped, matrix


def weights(draws, count):
    need(draws.shape[1] == count and draws.dtype == np.int64)
    index = draws+np.arange(len(draws), dtype=np.int64)[:, None]*count
    frequencies = np.bincount(index.ravel(), minlength=draws.size).reshape(draws.shape)
    need(np.all(frequencies.sum(axis=1) == count))
    return frequencies


def sample(cube, blocks, rng, chunk):
    """Generate the row-major article draws in even chunks with no skipped samples."""
    m = len(blocks)
    b, n, p = cube.shape
    need(b == 9 and n > 0 and chunk > 0 and chunk % 2 == 0)
    need(cube.dtype == np.int64 and np.max(np.abs(cube))*b*n < 2**52)
    items = cube.reshape(b*n, p).astype(np.float64)
    total = np.empty((m+1, p), dtype=np.int64)
    total[0] = cube.sum(axis=(0, 1))
    audit = sha256()
    for start in range(0, m, chunk):
        stop = min(m, start+chunk)
        examples = rng.integers(n, size=(stop-start, n), dtype=np.int64)
        audit.update(examples.astype("<i8", copy=False).tobytes())
        w = weights(examples, n)
        joint = blocks[start:stop, :, None]*w[:, None, :]
        need(np.all(joint.sum(axis=(1, 2)) == b*n))
        # Products, absolute partial sums and final sums are all exact
        # integers in binary64 at the sample sizes admitted here.
        result = joint.reshape(stop-start, -1).astype(np.float64) @ items
        total[start+1:stop+1] = result
        need(np.array_equal(total[start+1:stop+1], result))
    return total, audit.hexdigest()


def resample(cubes, number=N, chunk=128):
    need(set(cubes) == {"nlm", "med"} and type(number) is int and number > 0)
    rng = np.random.Generator(np.random.PCG64(SEED))
    indices = rng.integers(9, size=(number, 9), dtype=np.int64)
    blocks = weights(indices, 9)
    drawn = {"blocks": digest(indices.astype("<i8", copy=False).tobytes())}
    estimates = {}
    for k in ("nlm", "med"):
        estimates[k], drawn[k] = sample(cubes[k], blocks, rng, chunk)
    return estimates, drawn


def interval(values, denominator):
    """Element zero is the original estimate, all remaining elements are resamples."""
    need(denominator > 0 and values.ndim == 1 and values.dtype == np.int64)
    low, high = np.quantile(values[1:], (0.025, 0.975), method="linear")
    return [int(values[0])/denominator, float(low)/denominator, float(high)/denominator]


def decision(item, rule):
    estimate, low, high = item
    if rule == "positive":
        return low > 0
    if rule == "superior":
        return estimate >= DELTA and low > 0
    if rule == "retain":
        return low > -DELTA
    if rule == "bounded":
        return high < DELTA
    raise ValueError("Unknown comparison")


def analysis(counts, total):
    n = counts["n"]
    divisor = 9*n*FULL
    need(total.dtype == np.int64 and total.ndim == 2 and total.shape[1] == len(INDEX))

    def ref(label):
        return total[:, INDEX["fixed", 0, label]]

    def item(metric, g, arm="matched"):
        if g == 1:
            arm = "matched"
        if metric == "A":
            return ref("basic")+item("nD", g, arm)
        return total[:, INDEX[arm, g, metric]]

    measures, checks = {}, {}

    def record(name, values, rule, scale=1):
        need(name not in measures and type(scale) is int and scale >= 1)
        q = interval(values, divisor*scale)
        measures[name] = q
        checks[name] = decision(q, rule)

    def test(metric):
        a, b, c, d, e = [item(metric, g) for g in range(1, 6)]
        record(metric+".G5_G1", e-a, "superior")
        for arm in CONTROLS:
            record(metric+".G5_"+arm, e-item(metric, 5, arm), "superior")
        record(metric+".G5_G3", e-c, "positive")
        record(metric+".slope", -2*a-b+d+2*e, "positive", 10)
        for i, v in enumerate((b-a, c-b, d-c, e-d)):
            record(metric+"."+LENGTHS[i], v, "retain")

    for metric in ("A", "nD", "T"):
        test(metric)
    for k in tuple(measures):
        if k.startswith("A."):
            need(measures[k] == measures["nD"+k[1:]])
    record("A.G5", item("A", 5), "positive")
    record("T.G5", item("T", 5), "positive")
    record("C.G5_G1", np.zeros(len(total), dtype=np.int64), "bounded")
    rq3 = list(measures)
    test("nJ")
    for k in s.COMMON:
        record("J.vs_"+k, ref(k)+item("nJ", 5), "superior")
    rq4 = list(measures)[len(rq3):]
    need(len(rq3) == 33 and len(rq4) == 14)
    for k in s.FIXED:
        record("D.vs_"+k, ref(k)+item("nD", 5), "superior")
    for k in ("M", "H"):
        record("J.vs_"+k, item(k, 5)+item("nJ", 5), "superior")

    opportunity = {}
    for event in s.ERRORS+("wrong_keep",):
        for measure in (event, "cost_"+event):
            record("reduction."+measure, total[:, INDEX["saved", 0, measure]], "positive")
        if event == "wrong_keep":
            continue
        direction, alternative = event.split("_")
        opposite = ("miss" if direction == "harm" else "harm")+"_"+alternative
        record("complement."+event, -total[:, INDEX["saved", 0, "cost_"+opposite]], "bounded")
        # Opportunity counts are distinct papers, identical for all 153 slots.
        evidence = []
        for kind in ("better", "worse"):
            c, = {r[kind+"_"+alternative] for r in counts["rules"].values()}
            evidence.append(c)
        opportunity[event] = evidence
    deteriorations = [k for k, (x, _, hi) in measures.items()
                      if k.split(".")[1] in LENGTHS[:4] and x <= -DELTA and hi < 0]
    require = {"RQ3": rq3, "RQ4": rq4, "fixed": ["D.vs_"+k for k in s.FIXED],
               "credit": ["J.vs_M", "J.vs_H"]}
    for k in s.ERRORS:
        require[k] = ["reduction."+k, "reduction.cost_"+k, "complement."+k]
    failures = {g: [member for member in names if not checks[member]] for g, names in require.items()}
    for k, v in opportunity.items():
        if min(v) < 20:
            failures[k].append("insufficient_opportunity")
    passed = {k: not values for k, values in failures.items()}
    return dict(intervals=measures, criteria=checks, groups=require, failures=failures,
                eligible=opportunity, passed=passed, deteriorations=deteriorations)


def tempo(statistics, totals):
    entries = {}
    centered = None
    simultaneous = []
    for c in ("nlm", "med"):
        total = totals[c]
        divisor = 9*FULL*statistics[c]["n"]

        def value(arm, g, k):
            return total[:, INDEX[("matched" if g == 1 else arm), g, k]]

        for metric in TARGETS:
            for other in s.ARMS:
                def paired(g):
                    z = value("matched", g, metric)
                    return z if other == "matched" else z-value(other, g, metric)

                first, second, third, fourth, last = map(paired, range(1, 6))
                early = third-first
                late = last-third
                steps = [2*(second-first), 2*(third-second), 2*(fourth-third), 2*(last-fourth),
                         early, late, late-early]
                for label, vector in zip(LENGTHS, steps, strict=True):
                    index = ".".join((c, metric, other, label))
                    need(index not in entries)
                    entries[index] = interval(vector, 2*divisor)
                    if label == LENGTHS[-1]:
                        residual = np.abs(vector[1:]-vector[0])/(2*divisor)
                        centered = residual if centered is None else np.maximum(centered, residual)
                        simultaneous.append(index)
    need(len(entries) == 168 and len(simultaneous) == 24)
    half = float(np.quantile(centered, 0.95, method="linear"))
    bands = {name: [entries[name][0]-half, entries[name][0]+half] for name in simultaneous}
    return dict(intervals=entries, half=half, bands=bands)


def conclusions(results, pace):
    need(set(results) == {"nlm", "med"})
    joint = {k: all(v["passed"][k] for v in results.values()) for k in results["nlm"]["passed"]}
    reasons = [k for k in ("RQ3", "RQ4") if not joint[k]]
    for k, ci in pace["bands"].items():
        if ci[0] <= 0:
            reasons.append(k)
    for k, ci in pace["intervals"].items():
        if k.endswith((".matched.early", ".matched.late")) and ci[0] <= 0:
            reasons.append(k)
    # The corresponding source study has its own separate decision.
    return dict(both_sources=joint, acceleration=not reasons, failed_acceleration=reasons)


def report(folder, output, seal, replay):
    _, _, frozen = s.preflight(folder, output, seal, replay)
    stats, arrays = absorb(s.observations(folder, output, seal, replay), frozen["counts"])
    totals, fingerprints = resample(arrays)
    inferences = {k: analysis(stats[k], totals[k]) for k in ("nlm", "med")}
    timing = tempo(stats, totals)
    interpretation = conclusions(inferences, timing)
    for c, claims in inferences.items():
        for key in TARGETS:
            for label in LENGTHS[:4]:
                need(claims["intervals"][key+"."+label] ==
                     timing["intervals"][".".join((c, key, "matched", label))])
    code = {k: digest(s.f.content(s.f.HERE, k, 100000)) for k in
            ("mention_scores.py", "mention_inference.py", "ANALYSIS.md")}
    outcome = dict(seal=seal, verified=replay, code=code, summary=digest(encoded(stats)),
                   draws=N, seed=SEED, resampling=fingerprints, results=inferences,
                   pace=timing, interpretation=interpretation)
    return stats, outcome


def main():
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("seal")
    parser.add_argument("replay")
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    need(__debug__)
    summaries = report(args.folder, args.output, args.seal, args.replay)
    for k, table in zip(("aggregates.json", "inference.json"), summaries, strict=True):
        raw = encoded(table)
        if args.save:
            s.f.write(args.output, k, raw)
        need(s.f.content(args.output, k, 2**22) == raw)
        print(k, digest(raw))


if __name__ == "__main__":
    main()
