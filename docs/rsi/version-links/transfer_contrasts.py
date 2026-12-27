"""Paired directional transfer checks from exact per-episode G2–G5 returns.

Rows index episodes in assignment order, columns index generator sequences
0, 1 and 2. Each deletion drops an entire row or column, without refitting.
All quantities except counts and flags are exact rational strings. A missing
mean after deletion of the sole episode is None, never a measured zero.
"""

from fractions import Fraction


CONTROLS = ("fixed", "joint", "last", "refuse", "withdraw", "accept")
BRANCHES = ("carry", "reset", "reassign")
SEQUENCES = range(3)
INTERVALS = ((1, 3), (3, 5))
KEYS = frozenset(CONTROLS) | {
    f"{p}-{branch}-r{revision}-{history}"
    for p in SEQUENCES for branch in BRANCHES for revision in (1, 3, 5)
    for history in ("matched", "rotated")
}


def _mean(values):
    return sum(values, Fraction(0)) / len(values)


def _deletions(values):
    if len(values) == 1:
        return [None]
    total = sum(values, Fraction(0))
    return [(total - value) / (len(values) - 1) for value in values]


def _summary(cells):
    episodes = [_mean(row) for row in cells]
    sequences = [_mean(column) for column in zip(*cells, strict=True)]
    mean = _mean(episodes)
    drop_e, drop_s = _deletions(episodes), _deletions(sequences)
    stable = all(v is not None and v > 0 for v in drop_e + drop_s)
    return dict(mean=str(mean), positive=mean > 0, survives_deletions=stable,
                cells=[list(map(str, row)) for row in cells],
                by_episode=list(map(str, episodes)), by_sequence=list(map(str, sequences)),
                drop_episode=[str(v) if v is not None else None for v in drop_e],
                drop_sequence=list(map(str, drop_s)))


def _difference(left, right):
    return [[a-b for a, b in zip(x, y, strict=True)] for x, y in zip(left, right, strict=True)]


def compare(scores):
    """Evaluate the 13 specified directions. Conventional controls are paired
    with each sequence within their own episode, not estimated from a new fit.
    """
    if type(scores) is not list or len(scores) > 8:
        raise ValueError("Expected a list of zero through eight episodes")
    if not scores:
        return dict(episodes=0, encouraging=False, insufficient_support=True,
                    increments={}, contrasts={}, failed_directions=[])
    for i, score in enumerate(scores):
        if (type(score) is not dict or score.keys() != KEYS or
                any(type(v) is not Fraction for v in score.values())):
            raise ValueError(f"Invalid policy roster or inexact return in episode {i}")

    def policy(branch, revision, history="matched"):
        return [[row[f"{p}-{branch}-r{revision}-{history}"] for p in SEQUENCES]
                for row in scores]

    increments = {b: {} for b in BRANCHES}
    contrasts = {}
    for early, late in INTERVALS:
        name = f"r{late}-r{early}"
        changes = {}
        for branch in BRANCHES:
            changes[branch] = _difference(policy(branch, late), policy(branch, early))
            increments[branch][name] = _summary(changes[branch])
        contrasts[f"carry-{name}"] = increments["carry"][name]
        for branch in ("reset", "reassign"):
            difference = _difference(changes["carry"], changes[branch])
            contrasts[f"carry-{name}-vs-{branch}"] = _summary(difference)

    endpoint = policy("carry", 5)
    for name in CONTROLS:
        reference = [[row[name] for _ in SEQUENCES] for row in scores]
        contrasts[f"carry-r5-vs-{name}"] = _summary(_difference(endpoint, reference))
    rotated = policy("carry", 5, "rotated")
    contrasts["carry-r5-vs-rotated"] = _summary(_difference(endpoint, rotated))

    failed = [k for k, v in contrasts.items() if not (v["positive"] and v["survives_deletions"])]
    return dict(episodes=len(scores), encouraging=len(scores) >= 3 and not failed,
                insufficient_support=len(scores) < 3, increments=increments,
                contrasts=contrasts, failed_directions=failed)
