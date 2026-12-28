"""Exploratory pairing sensitivity of fixed aligned offers on development groups."""
from fractions import Fraction
from functools import cache
import json
from random import Random

import feedback
import forecast
import upgrade
from access import need, pack, sha


SEED = 25117
DRAWS = 512


def _costs(groups, programs):
    """Cache path costs by recipient group, prefix and intact donor outcome pair."""
    rules = {p: forecast.Rule(json.loads(p)) for p in dict.fromkeys(programs)}
    support = [tuple(forecast.case("support", "s", i, r) for i, r in enumerate(g["support"]))
               for g in groups]

    @cache
    def state(i, program):
        return forecast.freeze(rules[program], support[i])

    @cache
    def entry(i, k, h0):
        signals = forecast.case("target", "t", 0, [k, h0, 0, 0]).signals
        return {p: state(i, p).observe(signals) for p in rules}

    @cache
    def paths(i, k, h0, h1):
        _, (a, b), _ = forecast.errors([k, h0, h1, 0])
        t = Fraction(a - b, 1200)
        return {p: forecast.path(admission.entry.stable, admission.trial(t).warm)
                for p, admission in entry(i, k, h0).items()}

    @cache
    def costs(i, k, h0, h1, h2):
        codes = paths(i, k, h0, h1)
        _, (a, b), (c, d) = forecast.errors([k, h0, h1, h2])
        losses = a+c, b+c, b+d
        return tuple(losses[codes[p]] for p in programs)

    return costs


def _blocks(groups, costs, secondary):
    """One square matrix per allowed donor set, in batch and ascending k order."""
    def block(batch, members):
        recipients = [i for i, _ in members]
        matrix = [[costs(i, k, h0, donor[2], donor[3]) for _, donor in members]
                  for i, (k, h0, _, _) in members]
        return batch, recipients, matrix

    for batch in range(3):
        strata = [[] for _ in range(4)]
        for i in range(4*batch, 4*batch+4):
            for row in groups[i]["targets"]:
                if secondary and i % 4 < 2:
                    # Each screen row is fixed and cannot donate to a follow-up.
                    yield block(batch, [(i, row)])
                else:
                    strata[row[0]].append((i, row))
        for members in strata:
            if members:
                yield block(batch, members)


def _tables(blocks, *, rotate=False, rng=None):
    """Apply one donor mapping to all three lines and all four programs."""
    totals = [[0]*12 for _ in range(12)]
    for _, recipients, matrix in blocks:
        indices = list(range(len(matrix)))
        if rotate:
            indices = indices[1:] + indices[:1]
        elif rng is not None and len(indices) > 1:
            rng.shuffle(indices)
        for group, row, j in zip(recipients, matrix, indices, strict=True):
            target = totals[group]
            for col, loss in enumerate(row[j]):
                target[col] += loss
    return tuple(tuple(tuple(row[i:i+4]) for row in totals) for i in (0, 4, 8))


def _direct(groups, programs):
    raw = list(map(pack, groups))
    return tuple(tuple(tuple(forecast.loss(p, g, "entry") for p in programs[i:i+4])
                       for g in raw) for i in (0, 4, 8))


def _constant(matrix, parent, offer):
    # All assignment sums agree exactly iff all row-column interactions vanish.
    # Checking rectangles anchored at (0, 0) suffices, including repeated donors.
    base = [cell[parent] - cell[offer] for cell in matrix[0]]
    for row in matrix[1:]:
        shift = row[0][parent] - row[0][offer] - base[0]
        if any(cell[parent] - cell[offer] != b + shift
               for cell, b in zip(row, base, strict=True)):
            return False
    return True


def _invariant(blocks, actual, secondary):
    """Fix the original incumbent even if an earlier reassignment could displace it."""
    out = []
    for line, path in enumerate(actual):
        flags = []
        for g in (1, 2, 3):
            parent = 0 if g == 1 else path[g-2]
            flags.append(all(_constant(matrix, 4*line+parent, 4*line+g)
                             for b, _, matrix in blocks
                             if (b == g-1 if secondary else b < g)))
        out.append(flags)
    return out


def _active(real, alternate, secondary):
    paths = []
    for i, table in enumerate(real):
        other = table if alternate is None else alternate[i]
        if secondary:
            decisions = feedback.learn(table, other, "learned" if alternate is None else "rotated")
        else:
            decisions = upgrade.decide(table, other, "cumulative" if alternate is None else "shifted")
        paths.append([row["stack"][-1] for row in decisions])
    return paths


def _experiment(groups, programs, costs, real, secondary):
    blocks = list(_blocks(groups, costs, secondary))
    need(_tables(blocks) == real)
    rotated = _tables(blocks, rotate=True)
    if secondary:
        other = list(groups)
        for i in (2, 6, 10):
            other[i:i+2], _ = feedback.distort(groups[i:i+2])
    else:
        other, _ = upgrade.shift(groups)
    need(rotated == _direct(other, programs))
    actual = _active(real, None, secondary)
    different = [[0]*4 for _ in range(3)]
    same = 0
    rng = Random(SEED)
    for _ in range(DRAWS):
        shuffled = _active(real, _tables(blocks, rng=rng), secondary)
        same += int(shuffled == actual)
        for g in range(3):
            count = sum(shuffled[i][g] != actual[i][g] for i in range(3))
            different[g][count] += 1
    return dict(actual=actual, rotated=_active(real, rotated, secondary),
                different=different, same=same, invariant=_invariant(blocks, actual, secondary),
                actual_digest=sha(pack(real)), rotated_digest=sha(pack(rotated)))


def sensitivity(groups, tracks):
    """Report fixed-order line paths and per-generation histograms of changed lines.

    Each design restarts the same random seed. Counts of identical trajectories
    require all nine active indices to agree with the unpermuted path.
    """
    upgrade.shape({"development": groups}, ["development"], 12)
    offers = [tracks["aligned", i][1] for i in range(3)]
    need(all(len(items) == 4 for items in offers))
    programs = tuple(p for items in offers for p in items)
    costs = _costs(groups, programs)
    real = _direct(groups, programs)
    return dict(seed=SEED, draws=DRAWS,
                primary=_experiment(groups, programs, costs, real, False),
                secondary=_experiment(groups, programs, costs, real, True))
