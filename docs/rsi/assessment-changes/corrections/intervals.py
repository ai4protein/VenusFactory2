"""Paired intervals for pooled nonlinear summaries. NumPy is only needed here."""
import numpy as np

from effects import export
from measures import (BLOCKS, DELTA, GROUPS, LEVEL, MONTHS, PAIRS, STEPS, UNIT,
                      identifier, require)


DRAWS = 50_000
LEVEL_NAMES = ("gain", "move_rms", "alignment", "midpoint_gain")
COLUMNS = ("sampling", "from_group", "to_group", "reference", "alternative",
           "quantity", "undefined", "lower95", "upper95")


def multiplicities(samples, count):
    n = len(samples)
    offset = np.arange(n, dtype=np.int64)[:, None]*count
    return np.bincount((samples+offset).ravel(), minlength=n*count).reshape(n, count)


def weights(sizes, circular, draws):
    """Retain the same number of months, not necessarily the same number of articles."""
    n, k = len(BLOCKS), len(MONTHS)
    rng = np.random.Generator(np.random.PCG64(331702 if circular else 331701))
    indices = rng.integers(0, n, size=(draws, n), dtype=np.int64)
    if circular:
        starts = rng.integers(0, k, size=(draws, 8), dtype=np.int64)
        months = ((starts[:, :, None]+np.arange(3)) % k).reshape(draws, -1)[:, :k]
    else:
        months = rng.integers(0, k, size=(draws, k), dtype=np.int64)
    writers = multiplicities(indices, n)
    periods = multiplicities(months, k)
    totals = (periods @ np.asarray(sizes, dtype=np.int64))*n
    require(totals.min() > 0)
    products = writers[:, :, None]*periods[:, None, :]
    return products.reshape(draws, n*k).astype(np.float64), totals


def factors(sums, scale):
    """Gain, baseline error, displacement, cosine and the illustrative half step."""
    x, y, d = np.asarray(sums, dtype=np.float64).T
    benefit = (x-y)/scale
    s, m = np.sqrt(x/scale), np.sqrt(d/scale)
    cosine = np.divide(x-y+d, 2*np.sqrt(x*d), where=d > 0, out=np.full_like(d, np.nan))
    require(np.all(np.abs(cosine[d > 0]) <= 1+1e-12))
    half = (2*(x-y)+d)/(4*scale)
    return benefit, s, m, cosine, half


def contributions(first, second):
    """Average the three pairwise products over the possible positions of a substitution."""
    left = first[1:4]
    right = second[1:4]
    shift = [b-a for a, b in zip(left, right, strict=True)]
    terms = []
    for i, j, k in ((0, 1, 2), (1, 0, 2), (2, 0, 1)):
        mean = left[j]*left[k]+(left[j]*shift[k]+left[k]*shift[j])/2+shift[j]*shift[k]/3
        terms.append(2*shift[i]*mean)
    terms[1] -= right[1]**2-left[1]**2
    delta = second[0]-first[0]
    valid = (left[1] > 0) & (right[1] > 0)
    require(np.allclose(sum(terms)[valid], delta[valid], atol=2e-14, rtol=0))
    return delta, *terms


def interval(sample):
    require(not np.isinf(sample).any())
    bad = int(np.isnan(sample).sum())
    if bad:
        return bad, None, None
    low, high = np.percentile(sample, [2.5, 97.5], method="linear")
    return 0, f"{low:.9f}", f"{high:.9f}"


def table(cells, sizes, scores, changes, circular, draws):
    w, totals = weights(sizes, circular, draws)
    unit = UNIT*totals
    kind = "three_months" if circular else "months"
    for j, pair in enumerate(PAIRS):
        entries = np.array([[cells[m, identifier(group, b)][j] for group in GROUPS]
                            for b in BLOCKS for m in MONTHS], dtype=np.float64)
        require(entries.max()*len(BLOCKS)*len(MONTHS) < 2**53)
        raw = entries.reshape(len(BLOCKS)*len(MONTHS), -1)
        sampled = (w @ raw).reshape(draws, len(GROUPS), 3)
        point = entries.sum(axis=0)
        paths, central = {}, {}
        for i, group in enumerate(GROUPS):
            paths[group] = factors(sampled[:, i, :], unit)
            central[group] = factors(point[i:i+1], UNIT*len(BLOCKS)*sum(sizes))
            for metric in LEVEL_NAMES:
                if metric == "midpoint_gain" and pair[1] != "D":
                    continue
                column = LEVEL.index(metric)
                compare(scores[group, pair][column], central[group][column-2][0])
                yield (kind, "", group, *pair, metric, *interval(paths[group][column-2]))
        for a, b in STEPS:
            output = contributions(paths[a], paths[b])
            check = contributions(central[a], central[b])
            for name, value, single, samples in zip(DELTA, changes[a, b, pair], check, output, strict=True):
                compare(value, single[0])
                yield (kind, a, b, *pair, name, *interval(samples))


def compare(expected, calculated):
    if expected is None:
        require(np.isnan(calculated))
    else:
        require(abs(expected-calculated) < 2e-14)


def recompute(cells, sizes, scores, changes, draws=DRAWS):
    rows = []
    for circular in (False, True):
        rows.extend(table(cells, sizes, scores, changes, circular, draws))
    return export(COLUMNS, rows)
