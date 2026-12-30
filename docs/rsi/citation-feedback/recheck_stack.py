"""An independent arithmetic evaluator and stack reconstruction for every approval."""

from decimal import Decimal, localcontext
from fractions import Fraction as F
from functools import lru_cache
from operator import add, mul, sub

from recheck_rank import require

S = 1000000
START = dict(
    partition="d",
    credit="y",
    weight=1,
    choose=["add", "d", ["mul", 0.5, ["mul", "m", "n"]]],
    approve="d",
)
SYMBOLS = ("keep", "install", "restore")
BINARY = {"add": add, "mul": mul, "sub": sub, "max": max, "min": min}


def expression(x):
    if isinstance(x, list):
        return tuple(expression(v) for v in x)
    return x if type(x) is str else F(str(x))


def value(form, v):
    if type(form) is str:
        return v[form]
    if type(form) is F:
        return form
    op = form[0]
    lhs = value(form[1], v)
    if op == "ifpos":
        return value(form[2] if lhs > 0 else form[3], v)
    if op == "abs":
        return abs(lhs)
    rhs = value(form[2], v)
    if op == "div":
        n = lhs / rhs if abs(rhs) * S >= 1 else F(0)
    else:
        n = BINARY[op](lhs, rhs)
    return min(F(32), max(F(-32), n))


@lru_cache(maxsize=65536)
def signals(before, current):
    out = []
    for k in range(1, len(before)):
        columns = list(zip(*current, strict=True))
        delta = [row[k] - row[0] for row in columns]
        avg = F(sum(delta), 4)
        var = sum((d - avg) ** 2 for d in delta) / 12
        with localcontext() as ctx:
            ctx.prec = 40
            sem = round((Decimal(var.numerator) / Decimal(var.denominator)).sqrt())
        past = round(F(sum(before[k]) - sum(before[0]), 4))
        rival = round(F(sum(current[3 - k]) - sum(current[0]), 4)) if len(before) == 3 else 0
        out.append(
            (
                past,
                round(avg),
                sem,
                250000 * sum(v > 0 for v in delta),
                250000 * sum(v < 0 for v in delta),
                int(k == 2) * S,
                rival,
                S * int(len(before) == 3),
                round(F(sum(current[0]), 4)),
            )
        )
    return tuple(out)


@lru_cache(maxsize=65536)
def predict(form, row):
    v = {name: F(x, S) for name, x in zip("adswfroqb", row, strict=True)}
    return max(-S, min(S, round(S * value(form, v))))


def best(seq):
    largest = max(i for i in seq if i is not None)
    return seq.index(largest)


def check_common(journal, gate, choices, stale=False):
    approve = expression(gate)
    for q, chosen in zip(journal.judges, choices, strict=True):
        origin = tuple(journal.reference[i][0] for i in q)
        latest = origin if stale else tuple(journal.reference[i][1] for i in q)
        nums = [0] + [predict(approve, s) for s in signals(origin, latest)]
        require(best(nums) == int(chosen))


def prices(test, identity, slate, counts, offered):
    if test in ("active", "stale", "other", "suppressed"):
        votes = [0] + [predict(expression(identity["approve"]), entry) for entry in counts]
    elif test == "audit":
        votes = [0] + [s[1] for s in counts]
    elif test == "margin":
        votes = [0] + [s[1] - s[2] for s in counts]
    elif test == "fixed":
        votes = [0] * (1 + len(counts))
    elif test == "always":
        votes = [0, 1] + [0] * (len(counts) - 1)
    else:
        require(test == "no_return")
        votes = [0, counts[0][1]] + [0] * (len(counts) - 1)
    if offered in slate:
        votes[1] = None
    if test == "suppressed" and len(votes) == 3:
        votes[2] = None
    return votes


def check_path(name, events, offers, cards):
    current = [0]
    versions = [START] + [None if o is None else o["algorithm"] for o in offers]
    realized = [0]
    for g, record in enumerate(events, 1):
        actor = current[-1]
        prev = current[-2] if len(current) > 1 else None
        proposed = versions[g]
        rule = versions[actor]
        votes = None
        if proposed is None:
            action = "failed"
        elif rule == proposed:
            action = "repeat"
        else:
            possible = [actor, g] + ([] if prev is None else [prev])
            origin = 0 if name == "stale" else max(0, actor - 1)
            now = 0 if name == "stale" else g - 1
            before = tuple(cards[p][origin] for p in possible)
            instant = tuple(cards[p][now] for p in possible)
            votes = prices(
                name, rule, [versions[p] for p in current], signals(before, instant), proposed
            )
            action = SYMBOLS[best(votes)]
            if action == "install":
                current.append(g)
            elif action == "restore":
                current.pop()
        require([actor, prev, action, current[-1]] == list(record[:4]))
        require(record[4] is None if votes is None else votes == list(record[4]))
        realized.append(current[-1])
    require(len(realized) == 5)
    return realized
