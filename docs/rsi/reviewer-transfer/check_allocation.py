"""Verify a nine-menu maximum with exact quotas, preferring earlier actions."""

_SCALE = 3 ** 9
_PLACE = tuple(3 ** k for k in range(8, -1, -1))
_CYCLES = ((0, 1), (0, 2), (1, 2), (0, 1, 2), (0, 2, 1))


def check(scores, chosen, quotas):
    """Require maximum total reward, then the lexicographically least action list.

    Regard each changed menu as an edge from its current action to a new
    action. Equal counts balance every vertex, so a feasible change splits
    into simple cycles of length two or three. Each cycle uses each source
    once. Its best edges therefore use distinct menus and can be combined.
    No improving cycle is equivalent to global optimality.
    """
    if (type(quotas) is not tuple or len(quotas) != 3
            or any(type(q) is not int or q < 0 for q in quotas) or sum(quotas) != 9):
        raise ValueError("invalid quotas")
    if (type(chosen) not in (list, tuple) or len(chosen) != 9
            or any(type(a) is not int or not 0 <= a <= 2 for a in chosen)
            or any(chosen.count(a) != quotas[a] for a in range(3))):
        raise ValueError("invalid action counts")
    if type(scores) not in (list, tuple) or len(scores) != 9:
        raise ValueError("expected nine menus")

    # Subtract the action sequence as a nine-digit base-three integer.
    # Its entire range is smaller than one scaled unit of raw reward.
    best = [[None] * 3 for _ in range(3)]
    for row, source, place in zip(scores, chosen, _PLACE, strict=True):
        if type(row) is not tuple or len(row) != 3 or any(type(x) is not int for x in row):
            raise ValueError("expected three integer rewards per menu")
        for dest in range(3):
            if dest == source:
                continue
            gain = (row[dest] - row[source]) * _SCALE + (source - dest) * place
            if best[source][dest] is None or gain > best[source][dest]:
                best[source][dest] = gain

    for cycle in _CYCLES:
        if all(quotas[a] for a in cycle):
            delta = sum(best[cycle[i - 1]][a] for i, a in enumerate(cycle))
            if delta > 0:
                raise ValueError("a better feasible assignment exists")
