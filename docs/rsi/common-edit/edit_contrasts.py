"""Exact linear contrasts for common-start editing, in units of 1/80."""
from collections import Counter
from dataclasses import dataclass
from literature_http import need
from casebooks import ARMS

UNIT = 80   # five turns and top 16 per turn
FINAL = "paired5"
EARLY = "shared"
NEXT = ("paired2", "paired3", "paired4", FINAL)
REFERENCE = (EARLY, "initial", "displaced5", "withheld5", "regret")
BASELINES = ("static", "latest", "greedy", "frozen", "coupled", "cumulative",
             "no_review_return", "no_rank_return", "linear", "quadratic")
ERRORS = ("missed", "harmful_install", "harmful_return")
DIRECT = ("D1", "D2", "J1", "J2", "Z1", "Z2", "N")
GROUPS = ("ranking", "judgment", "history", "sustained", "errors", "active")
ALL = (1 << 80) - 1


@dataclass(frozen=True, slots=True)
class Test:
    group: str
    description: str
    terms: tuple
    minimum: bool

    def __post_init__(self):
        need(self.group in GROUPS and self.description and self.terms and type(self.minimum) is bool)
        need(all(v in (-1, 1) and a in ARMS and name in DIRECT + BASELINES + ERRORS for v, a, name in self.terms))

    def apply(self, measurements):
        return sum(sign * measurements[arm][column] for sign, arm, column in self.terms)


def terms(name, arm=FINAL, sign=1):
    if name in ("L1", "L2"):
        return ((sign, arm, "J" + name[-1]), (-sign, arm, "Z" + name[-1]))
    return ((sign, arm, name),)


def contrast(name, left=FINAL, right=EARLY):
    return terms(name, left) + terms(name, right, -1)


def plan():
    for label, name in zip(GROUPS[:3], ("D", "J", "L"), strict=True):
        two, one = name + "2", name + "1"
        for ref in REFERENCE:
            yield Test(label, two + "_vs_" + ref, contrast(two, right=ref), ref == EARLY)
        if name == "L":
            yield Test(label, "L2_vs_zero", terms(two), False)
        else:
            yield Test(label, one + "_vs_shared", contrast(one), False)
        increment = terms(two) + terms(one, sign=-1)
        yield Test(label, name + "_gain", increment, False)
        yield Test(label, name + "_extra_gain", increment + terms(two, EARLY, -1) + terms(one, EARLY), False)
    for name in ("D2", "J2", "L2"):
        for a, b in zip((EARLY, *NEXT[:-1]), NEXT, strict=True):
            yield Test("sustained", name + "_" + b + "_vs_" + a, contrast(name, b, a), False)
    for name in ERRORS:
        for ref in (EARLY, "displaced5", "withheld5"):
            yield Test("errors", name + "_reduction_vs_" + ref, contrast(name, ref, FINAL), False)
    for ref in REFERENCE:
        yield Test("active", "N_vs_" + ref, contrast("N", right=ref), ref == EARLY)
    for control in BASELINES:
        yield Test("active", "N_vs_" + control, terms("N") + terms(control, sign=-1), control == "static")


TESTS = tuple(plan())
LINEAR = tuple(t for t in TESTS if t.group != "errors")
need(Counter(t.group for t in TESTS) == dict(zip(GROUPS, (8, 8, 8, 12, 9, 15))))
need(len(set(t.description for t in TESTS)) == 60)


def check_paths(paths):
    need(set(paths) == set(ARMS))
    for rows in paths.values():
        need(set(rows) == set(DIRECT + BASELINES))
        for key, values in rows.items():
            need(len(values) == (5 if key in ("J1", "J2", "Z1", "Z2") else 1))
            need(all(type(x) is int and 0 <= x <= ALL and x.bit_count() == 16 for x in values))
        for k in ("1", "2"):
            need(rows["J" + k][0] == rows["Z" + k][0])


def precision(paths, flags, errors):
    check_paths(paths)
    need(type(flags) is int and 0 <= flags <= ALL and set(errors) == set(ARMS))
    result = {}
    for arm, row in paths.items():
        totals = {k: (5 // len(picks)) * sum((flags & x).bit_count() for x in picks) for k, picks in row.items()}
        need(set(errors[arm]) == set(ERRORS) and sum(errors[arm].values()) <= 5)
        for k, x in errors[arm].items():
            need(type(x) is int and 0 <= x <= 5)
            totals[k] = 16 * x
        for k in ("1", "2"):
            totals["L" + k] = totals["J" + k] - totals["Z" + k]
        result[arm] = totals
    return result


def exposure(paths):
    """Collapse all writers first. The same target labels apply to every comparison."""
    need(len(paths) == 12)
    counters = {a: {k: Counter() for k in DIRECT + BASELINES} for a in ARMS}
    for one in paths:
        check_paths(one)
        for arm, row in one.items():
            for name, picks in row.items():
                value = 5 // len(picks)
                for mask in picks:
                    counters[arm][name][mask] += value
    return counters


def bounds(paths):
    use = exposure(paths)
    spans = {}
    for test in LINEAR:
        weights = Counter()
        for sign, arm, key in test.terms:
            for mask, factor in use[arm][key].items():
                weights[mask] += sign * factor
        positions = [0] * 80
        for mask, weight in weights.items():
            if not weight:
                continue
            while mask:
                one = mask & -mask
                positions[one.bit_length() - 1] += weight
                mask ^= one
        up = sum(t for t in positions if t > 0)
        low = sum(t for t in positions if t < 0)
        need(up == -low)
        spans[test.description] = (low, up)
    return spans
