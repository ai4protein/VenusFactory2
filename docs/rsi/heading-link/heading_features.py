"""Make numerical covariates for a panel. Never attach query identities to the output."""

from collections import Counter
import re

import heading_allocation as allocation
from similarity import FEATURES, Library, SCALE
from transport import digest, need, pack

COUNT = allocation.role.SIZE
LIMITS = allocation.role.ANCHORS
STAGES = ("early", "teacher", "support", "extra", "test", "unused")


def hexadecimal(x):
    return type(x) is str and re.fullmatch("[0-9a-f]{64}", x) is not None


def position(j, side, q):
    need(type(j) is int and 0 <= j < sum(allocation.role.LIMIT))
    need(type(side) is int and side in (0, 1))
    need(type(q) is int and 0 <= q < LIMITS[side])
    return j, side, q


def stage(j, side, q):
    position(j, side, q)
    if side == 1 and q == 4:
        return "extra" if j >= 224 else "unused"
    if j < 164:
        return "early"
    if j < 200:
        return "teacher"
    if j >= 224 and side == 1 and q > 4:
        return "test"
    return "support"


def addresses(size, name):
    need(name in STAGES and 328 <= size <= sum(allocation.role.LIMIT))
    return [
        (j, side, k)
        for j in range(size)
        for side, count in enumerate(LIMITS)
        for k in range(count)
        if stage(j, side, k) == name
    ]


def bind(plan, j, side, q, index, nonce):
    need(hexadecimal(plan) and hexadecimal(nonce))
    need(type(index) is int and 0 <= index < COUNT)
    return digest(pack(["subject-headings", plan, *position(j, side, q), index, nonce]))


def array(x, n):
    need(isinstance(x, (tuple, list)) and len(x) == n)
    return x


def permutation(p):
    need(all(type(i) is int for i in array(p, COUNT)))
    need(sorted(p) == list(range(COUNT)))


def check_matrix(matrix):
    for row in array(matrix, COUNT):
        need(all(type(v) is int and 0 <= v <= SCALE for v in array(row, len(FEATURES))))
    need(all(max(col) in (0, SCALE) for col in zip(*matrix, strict=True)))


def score(records, order, side):
    """Record order determines queries. A distinct permutation determines title order."""
    permutation(order)
    array(records, COUNT)
    documents = [records[idx][0] for idx in order]
    df = Counter(w for doc in documents for w in set(doc))
    lib = Library(documents, {w for w, n in df.items() if n >= 3})
    output = []
    for _, (main, other) in records[: LIMITS[side]]:
        out = lib.score(tuple(reversed(main)), tuple(other))
        check_matrix(out)
        output.append(out)
    return output


def panel_without_extra(panels):
    a, b = array(panels, 2)
    array(a, LIMITS[0])
    array(b, LIMITS[1])
    return a, b[:4] + b[5:]


def decode(plan, name, rows, commitments, size):
    """Verify exactly the intended set and order of openings. No additional fields."""
    expected = addresses(size, name)
    need(len(expected) == len(rows) and name != "unused")
    seen = set()
    opened = {}
    occupied = set()
    for loc, row in zip(expected, rows, strict=True):
        j, s, k, idx, nonce = array(row, 5)
        need(position(j, s, k) == loc)
        need(nonce not in seen and (j, s, idx) not in occupied)
        need(bind(plan, *loc, idx, nonce) == commitments[loc])
        seen.add(nonce)
        occupied.add((j, s, idx))
        opened[loc] = idx
    return opened


def keys(opened):
    """Only the ordinary (8,8) and partially disclosed (8,4) panels are accepted."""
    result = {}
    for j in sorted({j for j, s, q in opened}):
        a = [opened[j, 0, k] for k in range(8)]
        b = [opened[j, 1, k] for k in [0, 1, 2, 3, 5, 6, 7, 8] if (j, 1, k) in opened]
        need(len(b) in (4, 8) and all((j, 1, k) in opened for k in range(4)))
        need(len(set(a)) == 8 and len(set(b)) == len(b))
        result[j] = (a, b)
    need(sum(len(a) + len(b) for a, b in result.values()) == len(opened))
    return result
