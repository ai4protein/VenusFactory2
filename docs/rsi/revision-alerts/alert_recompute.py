"""Rebuild the resampling distribution from terms and integer counts in a different order."""
import math

import numpy as np

import alert_contrasts as plan
from source import require, SUBJECTS


def matrix(rows, tests):
    table = np.zeros((30, 9, len(tests)), dtype=np.int64)
    freq = []
    for t, (records, _) in enumerate(rows):
        freq.append(records["fixed"]["n"])
        for j, test in enumerate(tests):
            for outcome, generation, arm, factor in test.terms:
                for k in range(9):
                    path = "shared" if generation == 1 else arm
                    key = "fixed" if generation == 0 else f"alert36-{k:02}-{path}-{generation}"
                    table[t, k, j] += records[key][outcome]*factor
    return np.asarray(freq, dtype=np.int64), table


def occurrences(raw):
    return np.stack([(raw == j).sum(axis=1) for j in range(raw.shape[1])], axis=1)


def quantile(sorted_column, numerator):
    lo, remainder = divmod((len(sorted_column)-1)*numerator, 40)
    if not remainder:
        return float(sorted_column[lo])
    return float((sorted_column[lo]*(40-remainder)+sorted_column[lo+1]*remainder)/40)


def near(value, expected):
    require(math.isfinite(value) and abs(value-expected) <= 2e-14, "different paired estimate")


def check(data, result, counts):
    count = counts["draws"]
    seen = 0
    full = plan.contrasts()
    for circular in (False, True):
        group = [c for c in full if not circular or c.sensitivity]
        rng = np.random.Generator(np.random.PCG64(361701+int(circular)))
        b = occurrences(rng.integers(9, size=9*count, dtype=np.int64).reshape(-1, 9))
        blocks = 10 if circular else 30
        tmp = rng.integers(30, size=count*blocks, dtype=np.int64).reshape(-1, blocks)
        if circular:
            tmp = np.concatenate((tmp, (tmp+1) % 30, (tmp+2) % 30), axis=1)
        m = occurrences(tmp)
        raw = {d: matrix(data[d], group) for d in SUBJECTS}
        denominators = {d: np.sum(m*raw[d][0][None, :], axis=1)*9 for d in SUBJECTS}
        joint = np.minimum(*denominators.values()) > 0
        require(count-int(joint.sum()) == counts["circular_omitted" if circular else "omitted"])
        b, m = b[joint], m[joint]
        for domain in SUBJECTS:
            n, table = raw[domain]
            sizes = denominators[domain][joint]
            ratios = np.empty((len(sizes), len(group)))
            scale = np.array([v.scale for v in group], dtype=np.int64)
            raw2 = table.reshape(270, len(group)).astype(float)
            for start in range(0, len(sizes), 1024):
                batch = slice(start, start+1024)
                weights = np.einsum("ij,ik->ijk", m[batch], b[batch]).reshape(-1, 270)
                ratios[batch] = weights.astype(float).dot(raw2)/(sizes[batch, None]*scale)
            ratios.sort(axis=0)
            for j, test in enumerate(group):
                value = result[domain][test.name]
                sums = table[:, :, j]
                near(value["point"], int(sums.sum())/(9*int(n.sum())*test.scale))
                key = "circular_" if circular else ""
                near(value[key+"low"], quantile(ratios[:, j], 1))
                near(value[key+"high"], quantile(ratios[:, j], 39))
                seen += 2
                if circular:
                    tails = np.sum(sums, axis=0)
                    require(sum(t > 0 for t in tails) == value["blocks_better"])
                    require(sum(t == 0 for t in tails) == value["blocks_tied"])
                    for axis, label, length in ((0, "month", 30), (1, "block", 9)):
                        gaps = []
                        for x in range(length):
                            if axis == 0 and (n[x] == 0 or n[x] == n.sum()):
                                continue
                            subset = np.delete(sums, x, axis=axis)
                            size = 8*int(n.sum()) if axis else 9*int(np.delete(n, x).sum())
                            gaps.append(int(subset.sum())/(size*test.scale))
                        near(value["drop_"+label+"_low"], min(gaps))
                        near(value["drop_"+label+"_high"], max(gaps))
    return seen
