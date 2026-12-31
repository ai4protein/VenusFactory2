"""All prospectively named comparisons, in integer units of 1/384.

Slots contain top-16 masks. A bound needs only these masks. Scoring is
separate and requires an explicit target annotation mask. Both use the same
pairing and the same ordering of writing arms, menus and turns.
"""
from dataclasses import dataclass
from math import lcm

from decision_trace import count, need
from shortlists import LIMIT, SIZE
from wave_summary import ARMS

STEPS = (2, 3, 4, 5)
SIZES = (1, 3, 4, 8, 12)
DENOMINATOR = lcm(*SIZES)
UNITS = DENOMINATOR * LIMIT
SECTIONS = ("succession", "history", "persistence", "evolving")
FIXED = ("static", "latest", "greedy", "frozen", "coupled", "cumulative",
         "no_review_return", "no_rank_return", "linear", "quadratic")
RESTARTS = ("probe", "fixed", "masked")
KEYS = ("S", "F", "Z")
GREAT = (1 << SIZE) - 1


@dataclass(frozen=True, slots=True)
class Test:
    group: str
    name: str
    pairs: tuple[tuple[tuple, tuple], ...]
    threshold: bool = False


def slot(metric, generation=5, arm=0):
    return (metric, arm, generation)


def paired(metric, start=1, end=5, arm=0, reference=None):
    """For differences of changes pair the arms at each time. G1 cancels exactly."""
    if reference is None:
        return ((slot(metric, end, arm), slot(metric, start, arm)),)
    return ((slot(metric, end, arm), slot(metric, end, reference)),
            (slot(metric, start, reference), slot(metric, start, arm)))


def history(start=1, end=5, foreign=False, reference=None):
    suffix = "*" if foreign else ""
    full = paired("F" + suffix, start, end, reference=reference)
    masked = paired("Z" + suffix, start, end, reference=reference)
    return full + tuple((b, a) for a, b in masked)


def plan():
    yield Test("succession", "S_change", paired("S"), True)
    yield Test("succession", "S_foreign", paired("S*"))
    for j in (1, 2):
        yield Test("succession", "S_vs_" + ARMS[j], paired("S", reference=j))
    yield Test("succession", "S_vs_base", paired("S", start=0))
    yield Test("succession", "S_vs_cumulative", ((slot("S"), slot("C")),))
    yield Test("history", "F_change", paired("F"), True)
    yield Test("history", "L_change", history(), True)
    yield Test("history", "L_foreign", history(foreign=True))
    yield Test("history", "L_final", ((slot("F"), slot("Z")),))
    for j in (1, 2):
        yield Test("history", "L_vs_" + ARMS[j], history(reference=j))
    for start in range(1, 5):
        yield Test("persistence", f"S_to_{start + 1}", paired("S", start, start + 1))
        yield Test("persistence", f"L_to_{start + 1}", history(start, start + 1))
    for label in FIXED:
        yield Test("evolving", "N_vs_" + label, ((slot("N"), slot(label)),), label == "static")
    for j in (1, 2):
        yield Test("evolving", "N_vs_" + ARMS[j], ((slot("N"), slot("N", arm=j)),))


TESTS = tuple(plan())
NAMES = tuple(t.name for t in TESTS)
NEEDED = frozenset(slot for test in TESTS for pair in test.pairs for slot in pair)


def select(code, series, arm, generation, book):
    """Three ordered menus, within each menu turns 2, 3, 4, 5."""
    need(code in KEYS and len(series) == 3 and all(len(m) == 5 for m in series))
    book[slot(code, generation, arm)] = tuple(v for menu in series for v in menu[1:])
    book[slot(code + "*", generation, arm)] = tuple(
        v for j, menu in enumerate(series) if j != arm for v in menu[1:])
    book[slot(code + "+", generation, arm)] = tuple(series[arm][1:])
    book[slot(code + ".end", generation, arm)] = tuple(menu[-1] for menu in series)
    for j, menu in enumerate(series):
        book[slot(code + "." + ARMS[j], generation, arm)] = tuple(menu[1:])


def verify(book):
    need(NEEDED.issubset(book))
    for key, values in book.items():
        need(type(key) is tuple and len(key) == 3 and key[1] in range(3) and key[2] in range(6))
        need(type(values) is tuple and len(values) in SIZES)
        need(all(count(x, GREAT) and x.bit_count() == LIMIT for x in values))
    for code in KEYS:
        for generation in (0, 1):
            first = book[slot(code, generation)]
            need(len(first) == 12 and all(first == book[slot(code, generation, j)] for j in (1, 2)),
                 "common baseline or G1 differs")
    for arm in range(3):
        need(book[slot("N", 0, arm)] == book[slot("static")])
        need(book[slot("D", 0, arm)] == book[slot("static")])
        need(book[slot("D", 1, arm)] == book[slot("D", 1)])
        need(book[slot("N", 1, arm)] == book[slot("N", 1)])
    need(book[slot("D")] == book[slot("latest")])
    need(len(book[slot("C")]) == 12)
    for test in TESTS:
        need(all(len(book[a]) == len(book[b]) for a, b in test.pairs))


def scale(k):
    need(k in SIZES and DENOMINATOR % k == 0)
    return DENOMINATOR // k


def difference(a, b):
    """An absolute precision bound in units, before observing labels."""
    need(len(a) == len(b))
    return scale(len(a)) * sum(LIMIT - (x & y).bit_count() for x, y in zip(a, b, strict=True))


def bounds(book):
    verify(book)
    return tuple(sum(difference(book[a], book[b]) for a, b in test.pairs) for test in TESTS)


def score(book, outcome):
    need(count(outcome, GREAT))
    verify(book)
    return {key: scale(len(group)) * sum((v & outcome).bit_count() for v in group)
            for key, group in book.items()}


def estimate(measures):
    return tuple(sum(measures[a] - measures[b] for a, b in test.pairs) for test in TESTS)


def examine(book, target):
    ceilings = bounds(book)
    scored = score(book, target)
    values = estimate(scored)
    need(all(abs(x) <= y for x, y in zip(values, ceilings, strict=True)))
    return values, scored
