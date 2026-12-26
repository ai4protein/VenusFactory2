"""Independent check of frequency-matched withdrawal targeting from strata."""
from fractions import Fraction
from math import isfinite, lcm
from operator import itemgetter
from random import Random


_PATHS = tuple(map(str, range(1, 13)))
_JUDGES = ("g1", "g2", "g3", "g4", "g5", "blind", "mixed", "fixed")
_DONORS = ("adaptive", "fixed", "blind", "mixed")
_STRATA = ("low", "high")
_COMPARISONS = ("g1", "mixed", "blind", "fixed", "zero")
_UNIT = 1_013_760_000
_FIELDS = ("n", "withdrawn", "z", "saved", "helpful", "harmful", "positive", "negative")


def _matrices(rows):
    per_block = len(_PATHS)*len(_JUDGES)*len(_DONORS)*len(_STRATA)
    if type(rows) is not list or not rows or len(rows) % per_block:
        raise ValueError("Incomplete stratified table")
    blocks = len(rows)//per_block
    totals = {j: [Fraction(0)]*(12*blocks) for j in _JUDGES}
    seen = set()
    for row in rows:
        if type(row) is not dict:
            raise ValueError("Expected stratum records")
        path, block = row.get("path"), row.get("block")
        judge, donor, stratum = row.get("judge"), row.get("donor"), row.get("stratum")
        if (path not in _PATHS or type(block) is not int or not 1 <= block <= blocks or
                judge not in _JUDGES or donor not in _DONORS or stratum not in _STRATA):
            raise ValueError("Invalid stratum key")
        key = path, block, judge, donor, stratum
        if key in seen:
            raise ValueError("Duplicate stratum")
        seen.add(key)
        if any(type(row.get(k)) is not int for k in _FIELDS):
            raise ValueError("Expected complete integer stratum statistics")
        n, w = row["n"], row["withdrawn"]
        if not 0 <= w <= n:
            raise ValueError("Invalid withdrawal frequency")
        if n:
            index = (int(path)-1)*blocks + block-1
            totals[judge][index] += row["saved"] + Fraction(w*row["z"], n)

    # A single exact integer scale permits the same sampled column indices
    # to be used for each contrast without rounding any individual cell.
    scale = lcm(*(v.denominator for values in totals.values() for v in values))
    ints = {j: [x.numerator*(scale//x.denominator) for x in values] for j, values in totals.items()}
    ints["zero"] = [0]*(12*blocks)
    matrices = {key: [x-y for x, y in zip(ints["g5"], ints[key], strict=True)]
                for key in _COMPARISONS}
    return matrices, blocks, scale


def _draws(matrices, blocks, draws):
    rng = Random(852014)
    samples = {key: [] for key in matrices}
    for _ in range(draws):
        offsets = [blocks*rng.randrange(12) for _ in range(12)]
        selected = [rng.randrange(blocks) for _ in range(blocks)]
        # Flattened Cartesian product, preserving every repeated row and column.
        take = itemgetter(*(offset+b for offset in offsets for b in selected))
        for key, vector in matrices.items():
            samples[key].append(sum(take(vector)))
    return samples


def _quantile(values, numerator):
    i, r = divmod((len(values)-1)*numerator, 400)
    if not r:
        return Fraction(values[i])
    return Fraction((400-r)*values[i] + r*values[i+1], 400)


def _finite(x):
    return type(x) is int or (type(x) is float and isfinite(x))


def verify(rows, estimates, draws=24000):
    """Check five G5 contrasts and two-sided adjusted intervals for one year."""
    if type(draws) is not int or draws <= 0:
        raise ValueError("Invalid draw count")
    if type(estimates) is not dict or set(estimates) != set(_COMPARISONS):
        raise ValueError("Expected five targeting contrasts")
    for key, record in estimates.items():
        if type(record) is not dict or not _finite(record.get("pp")):
            raise ValueError(f"Invalid estimate for {key}")
        ends = record.get("adjusted")
        if (type(ends) is not list or len(ends) != 2 or not all(map(_finite, ends))
                or ends[0] > ends[1]):
            raise ValueError(f"Invalid adjusted interval for {key}")
    matrices, blocks, scale = _matrices(rows)
    samples = _draws(matrices, blocks, draws)
    divisor = 12*blocks*_UNIT*scale
    error = 0.0
    for key, vector in matrices.items():
        ordered = sorted(samples[key])
        exact = Fraction(sum(vector)), _quantile(ordered, 1), _quantile(ordered, 399)
        supplied = estimates[key]["pp"], *estimates[key]["adjusted"]
        for name, value, actual in zip(("pp", "lower", "upper"), exact, supplied, strict=True):
            delta = abs(float(value/divisor) - actual)
            if delta > 1e-11:
                raise ValueError(f"Targeting {name} mismatch for {key}")
            error = max(error, delta)
    return dict(paths=12, blocks=blocks, strata=len(rows), cells=12*blocks*len(_JUDGES),
                contrasts=len(matrices), draws=draws, max_abs_error=error)
