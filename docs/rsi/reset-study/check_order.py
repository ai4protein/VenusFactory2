"""Independent census of scoring orders. Only archival() needs the old data."""
from bisect import bisect_left
from collections import defaultdict, namedtuple
from functools import lru_cache
from hashlib import sha256
from itertools import product
import json
from math import lcm


# Each journal has one of three period labels. Restrict to equal multiplicities.
ORDERS = tuple(tuple(i for period in range(3) for i, value in enumerate(labels)
                     if value == period)
               for labels in product(range(3), repeat=6)
               if labels.count(0) == labels.count(1) == 2)
Example = namedtuple("Example", "slot a b pair x y")


def _cell(s, t):
    # Strictly larger absolute sum than difference iff the factors have equal
    # nonzero sign. Use this alternative to the absolute-value implementation.
    return 2 * (s+t > 0) + (s*t > 0)


def _act(a, b):
    return "R" if a <= 0 else "W" if b <= -a else "A"


def _feedback(matrix, names, sources, start, seed):
    # Keep feedback fixed across scoring orders. Index zero is the absent batch.
    actual, shuffled = [], []
    for g in range(start, start+12):
        strata = defaultdict(list)
        batch = []
        for source, indexes in enumerate(sources):
            for i in indexes:
                l, r, h, k, c, d = map(int, matrix[g, i])
                e = Example(names[i], l+r, h+k, (c, d), _cell(l, r), _cell(h, k))
                strata[source, _act(e.a, e.b)].append(e)
                batch.append(e)
        actual.append(batch)
        for j in range(1, 17):
            prefix = f"{seed}|reset-precision-v1|{g+1}|{j}|"
            def rank(e):
                return sha256((prefix + e.slot).encode()).digest()
            moved = []
            for members in strata.values():
                ordered = sorted(members, key=rank)
                # Pass a donor's terminal pair to its predecessor.
                for i, donor in enumerate(ordered):
                    moved.append(ordered[i-1]._replace(pair=donor.pair))
            shuffled.append(moved)
    return [None, *actual, *shuffled]


def _cutoffs(batch, conditional):
    trial, stay = [0]*4, [0]*16
    if batch is None:
        return trial, stay
    for row in batch:
        c = sum(row.pair)
        if conditional:
            trial[row.x] -= row.b + (c if row.a + row.b > 0 else 0)
            stay[4*row.x + row.y] -= c
        else:
            trial[0] -= row.b + c
            stay[0] -= c
    if not conditional:
        return [trial[0]] * 4, [stay[0]] * 16
    return trial, stay


def _lookup(cuts):
    """Return the bit set of batches with a strictly smaller threshold."""
    keys, bits = [], [0]
    for index, cut in sorted(enumerate(cuts), key=lambda p: p[1]):
        keys.append(cut)
        bits.append(bits[-1] | (1 << index))
    return lambda signal: bits[bisect_left(keys, signal)]


def _voter(batches, conditional):
    tables = [_cutoffs(batch, conditional) for batch in batches]
    admit = [_lookup([t[0][i] for t in tables]) for i in range(4)]
    retain = [_lookup([t[1][i] for t in tables]) for i in range(16)]

    def vote(a, b, x, y):
        entered = admit[x](16*a)
        return entered, entered & retain[4*x+y](4*(a+b))
    return vote


def _score(rows, voters, order):
    """Count all training histories at once, keeping strict integer comparisons."""
    intact = (2**12-1) << 1
    factor = lcm(*(len(source) for source in rows))
    scale = factor * len(rows) * 400_000
    reference = 0
    totals = {name: defaultdict(int) for name in voters}
    for source in rows:
        w = factor // len(source)
        for item in source:
            l, r, h, k, t, u = (item[j] for j in order)
            a, b, c = l+r, h+k, t+u
            x, y = _cell(l, r), _cell(h, k)
            action = _act(a, b)
            baseline = (action != "R") * b + (action == "A") * c
            reference += w * (max(0, b, b+c) - baseline)
            for name, vote in voters.items():
                trial, kept = vote(a, b, x, y)
                if (trial & 1) != (action != "R") or (kept & 1) != (action == "A"):
                    raise ValueError("Empty update differs from reference")
                n = (trial & intact).bit_count()
                m = (kept & intact).bit_count()
                changes = 12-m if action == "A" else m
                error = c < 0 if action == "A" else c > 0
                sums = totals[name]
                sums["U"] += w * (b*n + c*m - 12*baseline)
                sums["P"] += w * (b*(trial >> 13).bit_count() + c*(kept >> 13).bit_count()
                                  - 192*baseline)
                sums["Z"] += w * (b*(trial & 1) + c*(kept & 1) - baseline)
                sums["corrected" if error else "introduced", action] += w*abs(c)*changes
    return totals, reference, scale


def _summarize(runs):
    total = sum(size for _, _, size in runs)
    out = dict(reference=sum(r for _, r, _ in runs)/total)
    for name in runs[0][0]:
        def amount(key):
            return sum(t[name][key] for t, _, _ in runs)
        result = dict(U=amount("U")/(total*12), P=amount("P")/(total*192),
                      Z=amount("Z")/total, D=(16*amount("U")-amount("P"))/(total*192))
        for kind in ("corrected", "introduced"):
            result[kind] = {act: amount((kind, act))/(total*12) for act in "RWA"}
        out[name] = result
    return out


@lru_cache(maxsize=1)
def replay():
    """Return the uniform mean and each individual allocation's point estimates."""
    from precision import archival

    seed, matrix, names, blocks, _ = archival()
    summary, per_order = {}, {}
    for label, first in (("one", 0), ("two", 29)):
        histories = _feedback(matrix, names, blocks["feedback"][1], first, seed)
        voters = {name: _voter(histories, name == "conditional")
                  for name in ("pooled", "conditional")}
        # Each group contains the same number of proposals from a given source.
        rows = [[tuple(map(int, matrix[g, i])) for g in range(first+12, first+29)
                 for i in ids] for ids in blocks[label][1]]
        scores = [_score(rows, voters, order) for order in ORDERS]
        summary[label] = _summarize(scores)
        per_order[label] = {order: _summarize([score]) for order, score in zip(ORDERS, scores)}
    return summary, per_order


def compute():
    return replay()[0]


def detailed():
    return {panel: {"".join(map(str, order)): {key: entry["conditional"][key]
                                               for key in ("U", "D")}
                    for order, entry in table.items()}
            for panel, table in replay()[1].items()}


if __name__ == "__main__":
    print(json.dumps(compute(), indent=2, allow_nan=False))
