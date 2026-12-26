"""Paired, crossed bootstrap for the forty sibling-study comparisons.

Each signed cell already includes all 48 offers. The cell is the numerator
of a contrast in units of 1/unit. No resampling takes place within a cell.
The 24,000 integer sums, in draw order, are hashed as little-endian int64.
"""

from hashlib import sha256, shake_256
from math import sqrt

import numpy as np

_DRAWS = 24_000
_TAIL = 1_600  # (0.05 / 40) / 2 = 1/1600
_SEEDS = {
    "2021": b"vf-sibling-bootstrap-v1|2021",
    "2020": b"vf-sibling-bootstrap-v1|2020",
    "topics": b"vf-sibling-bootstrap-v1|topics",
    "codes": b"vf-sibling-bootstrap-v1|codes",
}


def _weights(seed, axis, size):
    """One row of counts per draw of 'size' indices with replacement.

    Take consecutive little-endian 16-bit words from the SHAKE256 stream.
    Reject the incomplete final cycle before reducing modulo size. Separating
    streams by axis also keeps the path draws independent of packet count.
    """
    stream = shake_256(seed + b"|" + axis)
    need = _DRAWS * size
    stop = 65_536 - (65_536 % size)
    count = need + need // 100 + 64
    while True:
        words = np.frombuffer(stream.digest(2 * count), dtype="<u2")
        accepted = words[words < stop] if stop < 65_536 else words
        if len(accepted) >= need:
            break
        count *= 2
    indices = accepted[:need].astype(np.int64).reshape(_DRAWS, size)
    indices %= size
    indices += np.arange(_DRAWS, dtype=np.int64)[:, None] * size
    return np.bincount(indices.ravel(), minlength=need).reshape(_DRAWS, size)


def _quantile(samples, numerator, denominator):
    """Linear quantile at numerator/1600 with integer interpolation."""
    index, remainder = divmod((_DRAWS - 1) * numerator, _TAIL)
    below = int(samples[index])
    above = int(samples[index + 1])
    return ((_TAIL - remainder) * below + remainder * above) / (_TAIL * denominator)


def _deletions(total, sums, denominator):
    return [(total - int(sums.max())) / denominator, (total - int(sums.min())) / denominator]


def _summarize(cells, unit, paths, packets):
    rows, columns = cells.shape
    # Multiplicities are nonnegative. Bound even an all-one-cell draw and
    # every intermediate partial sum in the two integer contractions.
    bound = max(abs(int(cells.min())), abs(int(cells.max())))
    if bound * cells.size > np.iinfo(np.int64).max:
        raise OverflowError("a crossed bootstrap sum could exceed signed int64")
    denominator = cells.size * unit
    by_path = cells.sum(axis=1)
    by_packet = cells.sum(axis=0)
    total = int(by_path.sum())
    sums = ((paths @ cells) * packets).sum(axis=1)
    digest = sha256(sums.astype("<i8", copy=False).tobytes()).hexdigest()
    # Use unbounded integers for the sample variance before the final sqrt.
    values = sums.tolist()
    variance = _DRAWS * sum(x * x for x in values) - sum(values) ** 2
    se = sqrt(variance / (_DRAWS * (_DRAWS - 1) * denominator**2))
    sums.sort()
    lo = _quantile(sums, 1, denominator)
    hi = _quantile(sums, _TAIL - 1, denominator)
    return {
        "mean": total / denominator,
        "se": se,
        "lo": lo,
        "hi": hi,
        "passed": lo > 0 and hi > lo,
        "leave_one_path": _deletions(total, by_path, (rows - 1) * columns * unit),
        "leave_one_packet": _deletions(total, by_packet, rows * (columns - 1) * unit),
        "nonzero_paths": int(np.count_nonzero(by_path)),
        "active_paths": int(np.count_nonzero(cells.any(axis=1))),
        "sha256": digest,
    }


def intervals(values, unit, panel):
    """Summarize ten signed path-by-packet contrasts on one common panel.

    The SE is the sample standard deviation of the bootstrap means. The two
    deletion ranges use the original paired cells. A nonzero path has nonzero
    mean, while an active path has at least one nonzero cell. 'passed' checks
    just the adjusted interval, not the study's separate support criteria.
    """
    if panel not in _SEEDS:
        raise ValueError("unknown sibling panel")
    if isinstance(unit, bool) or not isinstance(unit, (int, np.integer)) or unit <= 0:
        raise ValueError("unit must be a positive integer")
    if len(values) != 10:
        raise ValueError("each panel requires ten contrasts")
    shape = None
    for cells in values.values():
        if not isinstance(cells, np.ndarray) or cells.dtype.kind != "i" or cells.itemsize != 8:
            raise TypeError("each contrast must be a signed int64 array")
        if cells.ndim != 2 or cells.shape[0] != 12 or not 5 <= cells.shape[1] <= 52:
            raise ValueError("expected 12 paths and 5 to 52 packets")
        if shape is not None and shape != cells.shape:
            raise ValueError("all contrasts must use the same path and packet axes")
        shape = cells.shape
    seed = _SEEDS[panel]
    paths = _weights(seed, b"paths", shape[0])
    packets = _weights(seed, b"packets", shape[1])
    return {
        name: _summarize(values[name], int(unit), paths, packets)
        for name in sorted(values)
    }
