"""Integrate over nominal period assignments on OLD development journals only."""
from itertools import combinations
import json
from pathlib import Path

import numpy as np

import precision as p
import power_scenarios as sim

HERE = Path(__file__).resolve().parent


def orders():
    positions = tuple(range(6))
    for a in combinations(positions, 2):
        rest = tuple(i for i in positions if i not in a)
        for b in combinations(rest, 2):
            c = tuple(i for i in rest if i not in b)
            yield a+b+c


def expand(data, schedules):
    """Keep one row per six-journal group. Integrate within each scoring path."""
    if data.ndim != 3 or data.shape[-1] != 6:
        raise ValueError("Expected groups x offers x six journals")
    return np.take(data, schedules, axis=-1).reshape(len(data), -1, 6)


def _sweep(test, training, original, integrated):
    base = np.ones(len(training), dtype=np.int64)
    scores = []
    for index, schedule in enumerate(orders()):
        values, _ = p.evaluate([x[..., schedule] for x in test], training, base)
        point = values.mean(axis=(1, 2, 3))
        if not index:
            for k, name in enumerate(p.COLUMNS):
                if abs(original["comparisons"][name]["mean"]-point[k]) > 1e-12:
                    raise ValueError("Original order does not reproduce")
        scores.append(point.tolist())
    summary = {}
    for name, series in zip(p.COLUMNS, np.array(scores).T):
        if abs(series.mean()-integrated["comparisons"][name]["mean"]) > 1e-12:
            raise ValueError("Reordered mean and direct integral differ")
        before = original["comparisons"][name]["simultaneous_half_width"]
        after = integrated["comparisons"][name]["simultaneous_half_width"]
        summary[name] = dict(mean=float(series.mean()), minimum=float(series.min()),
                             maximum=float(series.max()), positive=int((series>0).sum()),
                             negative=int((series<0).sum()), zero=int((series==0).sum()),
                             width_before=before, width_after=after, width_ratio=after/before)
    return dict(axes=list(p.COLUMNS), values=scores, summary=summary)


def run():
    original = json.loads((HERE/"precision_exact.json").read_bytes())
    seed, matrix, names, blocks, provenance = p.archival()
    if original["provenance"] != provenance or original["draws"] != p.DRAWS:
        raise ValueError("Development inputs changed")
    schedules = list(orders())
    report = dict(historical_only=True, plans=schedules, draws=p.DRAWS,
                  units="six-journal groups", matrix_sha256=provenance["values_sha256"])
    for arm, start in (("one", 0), ("two", 29)):
        training, altered = p.fit(matrix, blocks["feedback"][1], names, range(start,start+12), seed)
        if altered != original[arm]["terminal_permutation"]:
            raise ValueError("Changed feedback intervention")
        test = [matrix[start+12:start+29, rows] for rows in blocks[arm][1]]
        expanded = [expand(bank, schedules) for bank in test]
        stats = p.summarize(arm, expanded, training, seed, p.DRAWS)
        stats["sweep"] = _sweep(test, training, original[arm], stats)
        report[arm] = stats
    scales = np.asarray([[report[k]["comparisons"]["conditional "+m]["bootstrap_sd"]
                          for m in ("U","D")] for k in ("one","two")])
    report["sensitivity"] = dict(simulation_only=True, calibration=sim.CALIBRATION,
                                  validation=sim.VALIDATION, scales=scales.tolist(),
                                  scenarios=[sim.estimate(s,scales) for s in sim.SCENARIOS])
    return report


if __name__=="__main__":
    print(json.dumps(run(), sort_keys=True, indent=2, allow_nan=False))
