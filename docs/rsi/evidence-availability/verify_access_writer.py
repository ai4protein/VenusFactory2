"""Verify the treatment applied to each writing packet by a separate numerical replay."""
from collections import Counter
from fractions import Fraction
import json

from availability import need, pack, sha
import access_oracle as v


def key(*items):
    return sha(pack(["evidence-availability", *items]))


def information(panels):
    """Recalculate what the writer should see about fitting data."""
    outcomes, histogram, success, total = [], [0]*9, [0]*4, [0]*4
    for points, flags in panels:
        histogram[sum(flags)] += 1
        outcomes.extend(flags)
        for row, flag in zip(points, flags, strict=True):
            total[row.band] += 1
            success[row.band] += flag
    average = Fraction(sum(outcomes), len(outcomes))
    paired = Fraction(sum(i*(i-1)*n for i, n in enumerate(histogram)), len(panels)*56)
    r = max(Fraction(1, 65), min(Fraction(4, 5), (paired-average**2)/(average-average**2)))
    k = (1/r - 1)/64
    return dict(groups=len(panels), counts=histogram, bins=[list(t) for t in zip(success, total)],
                strength=v.nearest(1000*k.numerator, k.denominator))


def view(episode):
    return [[c.base, c.rich, c.grouped, c.pooled, *c.features] for c in episode.task.articles]


def mean(values):
    return v.nearest(sum(values), len(values))


def moments(items, names, unit):
    return [v.signed(sum(data[k]*value for data, value in items), unit*len(items)) if items else 0
            for k in names]


def examine(observations):
    counts = Counter()
    used, regret, group = [], [], {1: [], 2: []}
    for loss, selected, side, size in observations:
        options = [j for j in (1, 2) if loss[j] is not None]
        need(set(options) == set(side))
        counts[selected] += 1
        best = min(k for k in loss if k is not None)
        counts[9] += int(loss[selected] != best)
        used.append(Fraction(loss[selected], size))
        regret.append(Fraction(loss[selected]-best, size))
        for j in options:
            counts[j+2] += 1
            gain = loss[0]-loss[j]
            counts[2*j+3] += int(j == selected and gain <= -1000*size)
            counts[2*j+4] += int(not selected and gain >= 1000*size)
            group[j].append((side[j], gain*(4//size)))
    def middle(series):
        a = sum(series)/len(series)
        return v.nearest(a.numerator, a.denominator)
    return dict(counts=[counts[i] for i in range(10)], loss=middle(used), regret=middle(regret),
                moments=[moments(group[j], v.VIEW, 4000000) for j in (1, 2)])


def replay(block, arm, offers, rows):
    n = len(rows)
    g = len(offers)+1
    program = next((d for d in offers[::-1] if d is not None), v.ZERO)
    history = [v.ZERO, *offers] + [None]*(4-len(offers))
    shift = 1+int(key("shift", block, g), 16) % (n-1) if arm == "displaced" else 0
    visible = g != 1 and arm != "withheld"
    need(bool(n) == (g != 1))
    addresses = [(i+shift) % n for i in range(n)]
    need(sorted(addresses) == list(range(n)) and all((a != j) == bool(shift) for j, a in enumerate(addresses)))
    traces, aggregate, candidates, totals = [], [[], []], [], []
    positives, cold_errors, adaptive_errors = 0, [], []
    for i, row in enumerate(rows):
        x, y = view(row), row.truth[:4]
        need(y == row.task.support)
        forecasts = [None if a is None else v.estimate(x, y, a)[1] for a in history]
        forecasts_fixed = [list(s) for s in row.estimates]
        first = v.journey(y, forecasts_fixed, [program], rotation=i % 4)
        second = v.journey(y, forecasts, history)
        cold, hot, signals, updates = v.estimate(x, y, program)
        traces.append([v.entries(first), v.entries(second), cold[4:], hot[4:]])
        if not visible:
            continue
        reported = rows[addresses[i]].truth
        positives += sum(reported[4:])
        for a, b, c, d, truth in zip(signals, updates, cold[4:], hot[4:], reported[4:], strict=True):
            cold_errors.append((a, 1000*truth-c))
            adaptive_errors.append((b, 1000*truth-d))
        final = second[-1][0]
        methods = [s[4:] for s in forecasts_fixed] + [cold[4:], hot[4:], final[4][final[3]]]
        totals.extend([[(m[b]-1000*yj)**2 for m in methods] for b, yj in enumerate(reported[4:])])
        for k, path in enumerate((first, second)):
            for turn, (rec, evidence) in enumerate(path, 1):
                _, _, memory, choice, future = rec
                answer = reported[turn:turn+1 if turn < 4 else 8]
                side, costs = v.credit(evidence, choice, memory, future, answer)
                aggregate[k].append((costs, choice, side, len(answer)))
                for j, case in side.items():
                    example = [k, turn, choice, j, [case[s] for s in v.CREDIT]]
                    candidates.append((-v.score(program, "select", case), key("example", i, k, turn, j),
                                       [i, k, turn, j], example))
    selected, samples, journals = [], [], set()
    report = None
    if visible:
        for _, _, loc, example in sorted(candidates):
            if loc[0] not in journals:
                journals.add(loc[0])
                selected.append(loc)
                samples.append(example)
                if len(samples) == 8:
                    break
        need(len(samples) == 8)
        report = dict(groups=n, positives=positives, losses=[mean(items) for items in zip(*totals, strict=True)],
                      common=examine(aggregate[0]), own=examine(aggregate[1]), examples=samples,
                      rank=moments(cold_errors, v.RANK, 1000), probe=moments(adaptive_errors, v.PROBE, 1000))
    return report, dict(path=sha(pack(traces)), report=sha(pack(report)), locations=selected)


def verify(text, meta, prefix, fit, block, arm, proposals, rows):
    for item in proposals:
        if item is not None:
            v.canonical(item)
    report, record = replay(block, arm, proposals, rows)
    body = dict(generation=len(proposals)+1, reference=v.ZERO, fit=fit, proposals=proposals, report=report)
    need(pack(record) == pack(meta), "decision or selection mismatch")
    need(text == prefix+"\n"+pack(body).decode("ascii"), "numeric feedback mismatch")
    need(text.isascii() and len(text) <= 24000 and json.loads(text[len(prefix):]) == body)
