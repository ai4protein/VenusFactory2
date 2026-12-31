"""Exact, descriptive decomposition of decision changes on an exogenous menu."""
from collections import Counter
from itertools import permutations
import numpy as np

import hybrid_decisions as h
import outcome_data as o
from rank_data import need

SCALE = 5*o.FULL
COUNTS = (
    "decisions", "different_question", "different_action", "selected", "first",
    "selected_immediate", "first_immediate", "gained", "lost", "tied",
    "positive", "negative", "net", "immediate", "interaction")
MARGINS = ("gain", "loss", "tie", "positive", "negative", "net")


def from_subsets(table):
    """Numerators of three contributions with common denominator six."""
    need(table.dtype == np.int64 and table.ndim == 2 and table.shape[0] == 8)
    need(table.shape[1] > 0 and table.min() >= 0 and table.max() <= SCALE)
    values = []
    for bit in (1, 2, 4):
        weights = (2, 1, 2)
        total = sum(weights[m.bit_count()]*(table[m+bit]-table[m]) for m in range(8) if not m & bit)
        values.append(total)
    result = np.stack(values)
    need(np.array_equal(result.sum(axis=0), 6*(table[7]-table[0])))
    return result


def from_orders(table):
    credit = np.zeros((3, table.shape[1]), dtype=np.int64)
    for ordering in permutations(range(3)):
        current = table[0]
        code = 0
        for k in ordering:
            code |= 1 << k
            revised = table[code]
            credit[k] += revised-current
            current = revised
    return credit


def immediate(trace):
    ranks = trace[..., 5:8]
    need(np.all((ranks > 0) == (trace[..., 1:4] >= 0)))
    need(np.all(ranks[..., :2] > 0))
    return np.where(ranks == 0, 13, ranks).argmin(axis=-1)


def flat(trace):
    ranks = trace[..., 5:8]
    return np.all((ranks == 0) | (ranks == ranks[..., :1]), axis=-1)


def acquisition(selected, first, audit, menu):
    # Scheduled comparisons cannot depend on the action or question.
    need(np.array_equal(selected[..., 1:4], first[..., 1:4]))
    need(np.array_equal(selected[..., 1:8], audit[..., 1:8]))
    need(np.array_equal(audit[..., 8], immediate(selected)))
    need(np.all(first[..., 4] == np.arange(5)))
    need(np.array_equal(menu >= 0, selected[..., 1:4] >= 0))
    s, f = selected[..., 8], first[..., 8]
    pay = [o.selected(menu, action) for action in (s, f, immediate(selected), immediate(first))]
    need(all(z.min() >= 0 for z in pay))
    net = pay[0]-pay[1]
    greedy = pay[2]-pay[3]
    buckets = {}
    markers = (flat(first), flat(selected))
    for i, j in ((0, 0), (0, 1), (1, 0), (1, 1)):
        subset = (markers[0] == i) & (markers[1] == j)
        n = int(subset.sum())
        long = (n, int(np.sum(subset & (selected[..., 4] != first[..., 4]))),
                int(np.sum(subset & (s != f))), *(int(z[subset].sum()) for z in pay),
                *o.distribution(net[subset]), int(greedy[subset].sum()), int((net-greedy)[subset].sum()))
        values = Counter(dict(zip(COUNTS, long, strict=True)))
        need(values["gained"]+values["lost"]+values["tied"] == n)
        need(values["selected"]-values["first"] == values["net"] == values["positive"]+values["negative"])
        need(values["interaction"]+values["immediate"] == values["net"])
        buckets[i, j] = values
    need(sum(x["decisions"] for x in buckets.values()) == net.size)
    return buckets, [v.sum(axis=1) for v in pay]


def marginal(menu, choices, old, new, initial, terminal):
    need(choices.shape == (8, *menu.shape[:2]) and menu.shape[1:] == (5, 3))
    u = np.stack([o.selected(menu, v) for v in choices])
    need(np.all(u >= 0))
    scores = u.sum(axis=2, dtype=np.int64)
    need(np.array_equal(scores[0], initial) and np.array_equal(scores[7], terminal))
    shares = from_subsets(scores)
    need(np.array_equal(shares, from_orders(scores)))
    change = h.altered(old, new)
    for i, revised in enumerate(change):
        if not revised:
            need(not np.any(shares[i]))
            for k in range(8):
                need(np.array_equal(choices[k], choices[k ^ (1 << i)]))
    return change, shares, scores


def succession(rec, utility, offers):
    menu, _, chosen = o.values_and_actions(utility, rec)
    t = rec[..., 0]
    need(np.array_equal(t, rec[..., 1]))
    need(np.all(t >= 0) and np.all(t < np.arange(1, 6)))
    result = {}
    for g in range(1, 6):
        k = g-1
        for incumbent in range(g):
            mask = t[:, k] == incumbent
            row = o.diagnostics(menu[mask, k:k+1], rec[mask, k:k+1], offers[k] is None)
            delta = chosen[mask, k]-menu[mask, k, 0]
            need(int(delta.sum()) == row["gain_total"]-row["harm_total"])
            need(int(mask.sum()) == row["decisions"])
            result[g, incumbent] = row
    return result


def measure(b, choices, grouped, original, hybrids, ref, held, primary):
    cells, opportunities, _ = primary
    audits, changes, timing, all_utilities = {}, {}, {}, {}
    fixed = np.column_stack([held.values(rule) for rule in ref.fixed])
    need(len(hybrids) == len(h.COMBINATIONS))
    for arm in h.ARMS:
        versions = grouped[arm]
        utility = np.column_stack([held.values(draft.rank) for draft in versions])
        native = original[h.traces.KEYS.index((arm, "native", 5, "aligned"))]
        by_age = succession(native, utility, choices[b, arm])
        for g in range(1, 6):
            full = Counter()
            for idx in range(g):
                part = by_age[g, idx]
                timing[arm, g, idx] = part
                full.update(part)
            need(full == opportunities[arm, "native", g])
        for g in range(6):
            def trace(label):
                return original[h.traces.KEYS.index((arm, "judge", g, label))]
            observed = trace("aligned")
            menu, _, _ = o.values_and_actions(fixed, observed)
            subsets, scores = acquisition(observed, trace("first"), trace("audit"), menu)
            for mode, array in zip(("judge", "judge_first", "judge_audit"), scores[:3], strict=True):
                need(np.array_equal(array, cells[arm, mode, g]))
            for key, group in subsets.items():
                audits[(arm, g, *key)] = group
            if g == 0:
                continue
            start = h.COMBINATIONS.index((arm, g, 0))
            arr = hybrids[start:start+8]
            need(np.array_equal(arr[7], observed[..., 8]))
            previous = original[h.traces.KEYS.index((arm, "judge", g-1, "aligned"))]
            need(np.array_equal(arr[0], previous[..., 8]))
            changed, split, scores = marginal(menu, arr, versions[g-1], versions[g],
                                               cells[arm, "judge", g-1], cells[arm, "judge", g])
            for i, label in enumerate(h.LABELS):
                changes[arm, g, label] = (int(changed[i]), split[i])
            all_utilities[arm, g] = scores
    return audits, changes, timing, all_utilities
