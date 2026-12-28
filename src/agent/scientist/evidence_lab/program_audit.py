"""Audit complete screening-program choices offline, without altering a running stack."""
from collections import Counter, defaultdict
from itertools import combinations

ROLES = ("keep", "install", "restore")


def _need(condition):
    if not condition:
        raise ValueError("Invalid comparison of program choices")


def _values(scores):
    _need(type(scores) in (list, tuple) and len(scores) == 3)
    _need(all(type(x) is int and 0 <= x <= 2 for x in scores))


def errors(scores):
    """Counterfactual action costs. A switch has to beat keeping to add value.

    Failure to switch costs the best available gain. Switching to a less
    helpful alternative can also incur regret without causing a loss.
    """
    _values(scores)
    keep, install, restore = scores
    return max(scores) - keep, max(0, keep - install), max(0, keep - restore)


def winners(scores):
    _values(scores)
    return tuple(i for i, score in enumerate(scores) if score == max(scores))


def signature(pairs):
    """Multiplicity of each three-way article membership vector."""
    _need(type(pairs) in (list, tuple) and len(pairs) == 3)
    for pair in pairs:
        _need(type(pair) in (list, tuple) and len(pair) == 2)
        _need(all(type(x) is int and 0 <= x < 8 for x in pair) and pair[0] != pair[1])
    counts = [0] * 8
    for slot in range(8):
        counts[sum(1 << i for i, pair in enumerate(pairs) if slot in pair)] += 1
    return tuple(counts)


def features(pairs, rankers, initial):
    """No target labels. Distances, support from fixed methods, initial-version flags."""
    signature(pairs)
    _need(type(initial) in (tuple, list) and len(initial) == 2 and all(type(x) is bool for x in initial))
    _need(type(rankers) in (list, tuple) and len(rankers) == 4)
    for r in rankers:
        _need(type(r) in (list, tuple) and len(r) == 8 and
              all(type(x) is int for x in r) and set(r) == set(range(8)))
    distances = tuple(len(set(a) - set(b)) / 2 for a, b in combinations(pairs, 2))
    support = [sum(len(set(pair).intersection(r[:2])) for r in rankers) for pair in pairs]
    return distances + tuple((a - support[0]) / 8 for a in support[1:]) + tuple(map(float, initial))


def rotation(journals):
    """Return source positions and the attainable cross-journal count.

    A contiguous run longer than half of the stratum forces at least
    twice its length minus n within-journal assignments. Rotating by
    the largest run after grouping achieves this bound, including ties.
    """
    _need(type(journals) in (list, tuple) and len(journals) > 0)
    _need(all(type(j) is int and j >= 0 for j in journals))
    order = sorted(range(len(journals)), key=journals.__getitem__)
    largest = max(Counter(journals).values())
    n = len(order)
    bound = min(n, 2 * (n - largest))
    donor = [None] * n
    for k, pos in enumerate(order):
        donor[pos] = order[(k + largest) % n]
    _need(sum(journals[i] != journals[d] for i, d in enumerate(donor)) == bound)
    return donor, bound


def reassign(journals, menus, actions, pairs, *, within_menu=True):
    """Plan a whole-return permutation. No payoffs are used in the plan."""
    _need(type(within_menu) is bool)
    groups = defaultdict(list)
    for i, (j, m, a, options) in enumerate(zip(journals, menus, actions, pairs, strict=True)):
        _need(type(m) is int and m >= 0 and type(a) is int and 0 <= a <= 2)
        groups[(m if within_menu else None, a, signature(options))].append(i)
    donor = [None] * len(journals)
    possible = 0
    for group in groups.values():
        local, bound = rotation([journals[i] for i in group])
        for i, source in zip(group, local, strict=True):
            donor[i] = group[source]
        possible += bound
    _need(sorted(donor) == list(range(len(journals))))
    return donor, possible
