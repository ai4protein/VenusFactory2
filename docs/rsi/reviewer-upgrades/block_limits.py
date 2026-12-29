"""Paired sensitivity limits conditional on a shared bank of candidate rules.

The journal, author-block and crossed resamples retain the same candidate
bank. They do not guarantee performance across independent retraining runs.
"""

from random import Random


BLOCKS = 8
SCALE = 10_000
LIMITS = ("lower_journals", "lower_blocks", "lower_both")


def _validate(panels, sizes, unit, seed, family, draws):
    if (type(sizes) is not tuple or len(sizes) != 2
            or any(type(n) is not int or n <= 0 for n in sizes)):
        raise ValueError("Expected two positive period sizes")
    if (type(seed) is not int or type(draws) is not int or draws < 2
            or any(type(x) is not int or x <= 0 for x in (unit, family))):
        raise ValueError("Invalid seed, draw count, unit or comparison family size")
    if type(panels) is not dict or not panels:
        raise ValueError("Expected named paired differences")
    n = sum(sizes)
    for key, panel in panels.items():
        if type(key) is not str or not key.strip() or type(panel) is not list or len(panel) != BLOCKS:
            raise ValueError("Expected eight author blocks per named contrast")
        for row in panel:
            if type(row) is not list or len(row) != n or any(type(x) is not int for x in row):
                raise ValueError("Expected one integer per journal in block order")


def _distributions(panels, sizes, seed, draws):
    """Use carry-free integer sums for the same sampled columns of every row."""
    first, second = sizes
    n = first + second
    rows = [panel[b] for b in range(BLOCKS) for panel in panels]
    # Each journal packs consecutive blocks, with one field per contrast.
    # Shift signed cells to [0, 2*offset]. Even repeating a maximal cell
    # BLOCKS*n times cannot carry into its neighbor. Remove the shift once.
    offset = max(abs(x) for row in rows for x in row)
    bias = BLOCKS * n * offset
    width = max(1, (2 * bias).bit_length())
    mask = (1 << width) - 1
    stride = width * len(panels)
    block_mask = (1 << stride) - 1
    columns = [sum((x + offset) << (width * i) for i, x in enumerate(column))
               for column in zip(*rows, strict=True)]

    def split(packed):
        return [(packed >> (b * stride)) & block_mask for b in range(BLOCKS)]

    original = split(sum(columns))
    distributions = [[[] for _ in LIMITS] for _ in panels]
    draw = Random(seed).randrange
    for _ in range(draws):
        blocks = [draw(BLOCKS) for _ in range(BLOCKS)]
        journals = [draw(first) for _ in range(first)]
        journals.extend(first + draw(second) for _ in range(second))
        sampled = split(sum(map(columns.__getitem__, journals)))
        totals = (sum(sampled), sum(original[b] for b in blocks), sum(sampled[b] for b in blocks))
        for kind, total in enumerate(totals):
            for series in distributions:
                series[kind].append((total & mask) - bias)
                total >>= width
    return distributions


def summarize(panels: dict[str, list[list[int]]], sizes: tuple[int, int],
              unit: int, seed: int, family: int, draws: int = 20_000) -> dict:
    """Summarize paired loss reductions in units of 10,000 / unit.

    Align rows by author block and columns by journal across all panels.
    The two periods occupy contiguous columns. All three limits use the
    one-sided 0.05 / family percentile. positive requires all three to be
    strictly positive before floating-point conversion.
    """
    _validate(panels, sizes, unit, seed, family, draws)
    n = sum(sizes)
    denominator = BLOCKS * n * unit
    divisor = 20 * family
    rank, remainder = divmod(draws - 1, divisor)
    distributions = _distributions(list(panels.values()), sizes, seed, draws)
    results = {}
    for (name, panel), series in zip(panels.items(), distributions, strict=True):
        rows = list(map(sum, panel))
        total = sum(rows)
        early = sum(sum(row[:sizes[0]]) for row in panel)
        result = {
            "mean": SCALE * total / denominator,
            "periods": [SCALE * x / (BLOCKS * size * unit)
                        for x, size in zip((early, total - early), sizes, strict=True)],
            "blocks": [SCALE * x / (n * unit) for x in rows],
            "omit": [SCALE * (total - x) / ((BLOCKS - 1) * n * unit) for x in rows],
        }
        positive = True
        for key, values in zip(LIMITS, series, strict=True):
            values.sort()
            lower = (divisor - remainder) * values[rank] + remainder * values[rank + 1]
            result[key] = SCALE * lower / (divisor * denominator)
            positive = positive and lower > 0
        result["positive"] = positive
        results[name] = result
    return results
