"""Compare completed checkpoints under a common cap on recorded additional tokens."""
from bisect import bisect_right
from collections import Counter
from itertools import accumulate
from typing import NamedTuple

from editions import need
from monthly import WRITERS, MONTHS, histories, item


ARMS = ("paired", "displaced", "withheld")
REFERENCES = ("initial", *ARMS[1:])
SCORES = ("C", "D", "A", "J", "E")
INDEX = tuple((ref, key) for ref in REFERENCES for key in SCORES)
COUNTERS = ("total_tokens", "output_tokens")
GENERATIONS = range(1, 6)


def costs(receipts, unit):
    """G1 is shared. Never drop a billed attempt because its rule was rejected."""
    need(unit in COUNTERS)
    by_id = {r["case"]: r["usage"][unit] for r in receipts}
    need(len(receipts) == len(by_id) == 180 and set(by_id) == set(histories()[1:]))
    ledger = {}
    missing = 0
    for arm in ARMS:
        for b in range(WRITERS):
            tokens = [by_id[item(b, arm, g)] for g in range(2, 6)]
            need(all(x is None or (type(x) is int and x >= 0) for x in tokens))
            if None in tokens:
                missing += tokens.count(None)
            else:
                ledger[arm, b] = tuple(accumulate(tokens, initial=0))
    return (None if missing else ledger), missing


def ticks(ledger):
    """Inclusive integer allowances, including zero and the final completion."""
    points = sorted({t for path in ledger.values() for t in path})
    need(points and points[0] == 0)
    yield from zip(points, [t-1 for t in points[1:]] + [points[-1]], strict=True)


def weights(path, horizon):
    need(len(path) == 5 and 0 == path[0] <= path[1] <= path[2] <= path[3] <= path[4] <= horizon)
    return tuple(b-a for a, b in zip(path, (*path[1:], horizon+1), strict=True))


class State(NamedTuple):
    generations: tuple
    used: int
    scores: dict


def checkpoint(table, ledger, arm, cap):
    paths = [ledger[arm, b] for b in range(WRITERS)]
    stages = [bisect_right(path, cap) for path in paths]
    rows = [table[item(b, arm, g)] for b, g in enumerate(stages)]
    return State(tuple(stages.count(i) for i in GENERATIONS),
                 sum(path[g-1] for path, g in zip(paths, stages, strict=True)),
                 {k: sum(row[k] for row in rows) for k in SCORES})


def improvements(current, reference):
    """Positive favors paired. The algebra of the adaptation gain reverses its sign."""
    result = {}
    for arm in REFERENCES:
        for k in SCORES:
            delta = current[k] - reference[arm][k]
            result[arm, k] = delta if k == "A" else -delta
        need(result[arm, "A"] == result[arm, "D"] - result[arm, "C"])
    return result


def trace(ledger, total):
    """Integrate the step function. Differences are exact sums over all block pairs."""
    start = {k: sum(total[item(b, "paired", 1)][k] for b in range(WRITERS)) for k in SCORES}
    points, areas = [], Counter()
    durations = {pair: Counter() for pair in INDEX}
    for low, high in ticks(ledger):
        width = high - low + 1
        need(width > 0)
        now = {arm: checkpoint(total, ledger, arm, low) for arm in ARMS}
        for arm, state in now.items():
            need(state.used <= WRITERS*low and sum(state.generations) == WRITERS)
            points.append((low, high, arm, state))
        references = {"initial": start, **{arm: now[arm].scores for arm in ARMS[1:]}}
        for pair, delta in improvements(now["paired"].scores, references).items():
            areas[pair] += width*delta
            durations[pair][(delta > 0) - (delta < 0)] += width
    need(all(s.generations[-1] == WRITERS for _, _, _, s in points[-len(ARMS):]))
    return points, areas, durations


def integrate(ledger, months, horizon):
    """A second calculation by block and month using whole checkpoint durations."""
    width = {key: weights(p, horizon) for key, p in ledger.items()}
    cube = []
    for b in range(WRITERS):
        cells = []
        for source in months:
            weighted = {}
            for arm in ARMS:
                scores = [source[item(b, arm, g)] for g in GENERATIONS]
                weighted[arm] = {k: sum(w*s[k] for w, s in zip(width[arm, b], scores, strict=True))
                                 for k in SCORES}
            initial = source[item(b, "paired", 1)]
            weighted["initial"] = {k: initial[k]*(horizon+1) for k in SCORES}
            effects = improvements(weighted["paired"], weighted)
            cells.append([effects[pair] for pair in INDEX])
        need(len(cells) == MONTHS)
        cube.append(cells)
    return cube
