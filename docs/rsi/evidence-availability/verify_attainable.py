"""Use squared errors on every four-flag pattern, without knowing which one occurred."""
from functools import lru_cache

import numpy as np

from availability import need, sha
from verify_access_statistics import calculations, interpolated

BITS = np.array([[(mask >> b) & 1 for b in range(4)] for mask in range(16)], dtype=np.int64)


@lru_cache(maxsize=4096)
def expense(prediction):
    need(len(prediction) == 4 and all(type(p) is int and 10 <= p <= 990 for p in prediction))
    return ((1000*BITS-prediction)**2).sum(axis=1)


def outcomes(pair):
    source, facts = pair
    costs = {}
    const = facts["reference"]
    fixed = 4*expense(tuple(const["fixed_update"]))
    fitted = 4*expense(tuple(const["fitted_update"]))
    for r in facts["results"]:
        key = r["block"], r["arm"], r["generation"]
        need(key not in costs)

        def terminal(label):
            *_, selected, forecasts = r[label][-1]
            return 4*expense(tuple(forecasts[selected]))

        c = 4*expense(tuple(r["cold"]))
        d = 4*expense(tuple(r["direct"]))
        j = 0
        for k, step in enumerate(r["common"]):
            chosen = tuple(step[-1][step[-2]])
            if k == 3:
                j = j+expense(chosen)
            else:
                need(len(chosen) == 1)
                j += 4*(1000*source["known"][k+1]-chosen[0])**2
        costs[key] = dict(C=c, D=d, A=c-d, J=j, E=terminal("active"), F=terminal("frozen"),
                          P=terminal("empirical"), K=fixed, B=fitted)
    need(len(costs) == 180)
    return costs


def enumerate_costs(stream):
    groups = [outcomes(pair) for pair in stream]
    table = {}
    for arm in ("paired", "withheld", "displaced"):
        for generation in range(1, 6):
            cells = {}
            for name in "CDAJEFPKB":
                cells[name] = np.array([[g[b, arm, generation][name] for g in groups]
                                        for b in range(12)], dtype=np.int64)
            table[arm, generation] = cells
    fields, matrices = zip(*calculations(table), strict=True)
    return list(fields), np.stack(matrices)


def maximum_draws(data, seed, repeats):
    count, blocks, journals, masks = data.shape
    need(blocks == 12 and masks == 16 and repeats >= 1 and 0 < journals <= 10_000)
    need(int(np.abs(data).max())*journals*blocks < 2**52)
    rng = np.random.Generator(np.random.PCG64(seed))
    chosen = rng.integers(0, blocks, (repeats, blocks), dtype=np.int64)
    frequencies = np.eye(blocks)[chosen].sum(axis=1)
    values = np.ascontiguousarray(data.transpose(1, 0, 2, 3).reshape(blocks, -1), dtype=np.float64)
    samples = np.empty((repeats, count), dtype=np.int64)
    for i in range(0, repeats, 32):
        weights = frequencies[i:i+32]
        positions = rng.integers(0, journals, (len(weights), journals), dtype=np.int64)
        combined = (weights @ values).reshape(len(weights), count, journals, masks)
        best = combined.max(axis=3)
        total = np.take_along_axis(best, positions[:, None, :], axis=2).sum(axis=2)
        need(np.array_equal(total, np.trunc(total)))
        samples[i:i+32] = total
    return samples


def evaluate(stream, seed, repeats):
    fields, values = enumerate_costs(stream)
    need(len(fields) == len(set(fields)) == 37)
    # The primary procedure reports an ordered array of all sixteen integer values.
    summed = values.sum(axis=1)
    low = summed.min(axis=-1).sum(axis=1)
    high = summed.max(axis=-1).sum(axis=1)
    draws = maximum_draws(values, seed, repeats)
    numerators = []
    for column in draws.T:
        upper = 40*interpolated(np.sort(column), 1)
        need(upper.denominator == 1)
        numerators.append(upper.numerator)
    return fields, values.shape[2], sha(values.astype("<i8").tobytes()), low, high, numerators, draws
