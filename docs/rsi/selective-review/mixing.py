"""Eight live combinations of adjacent programs, never fit to the audit data."""
from rounds import Program, need

PARTS = ("sample", "edit", "gate")


def combinations(left, right):
    before, after = left.export(), right.export()
    return [Program({k:(after if bits & (1 << j) else before)[k]
                     for j, k in enumerate(PARTS)}) for bits in range(8)]


def allocate(hits):
    """Return component contributions in sixths of a terminal hit."""
    need(len(hits) == 8 and all(type(x) is int and 0 <= x <= 8 for x in hits))
    result = []
    for bit in (1, 2, 4):
        rest = 7 ^ bit
        result.append(sum((hits[m+bit]-hits[m]) * (2 if m in (0, rest) else 1)
                          for m in range(8) if not m & bit))
    need(sum(result) == 6*(hits[7]-hits[0]))
    return dict(zip(PARTS, result))
