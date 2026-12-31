"""Independent integer evaluation of *already validated* credit and choice expressions.

No ranking engine, controller object or study data is imported. The replay consumes
the recorded immediate features and the same delayed reciprocal ranks as the policy.
"""
from functools import lru_cache
from math import prod
import re


def round_unit(n, d):
    q, r = divmod(abs(n) * 1000, d)
    value = min(1000, q + (2 * r >= d))
    return -value if n < 0 else value


@lru_cache(maxsize=1024)
def terms(expression):
    result = []
    for part in expression.split():
        m = re.fullmatch(r"(-?\d{1,3})([a-z]{0,2})", part)
        if not m:
            raise ValueError("invalid term")
        result.append((int(m[1]), tuple(m[2]), 1000 ** (2-len(m[2]))))
    if not 1 <= len(result) <= 16:
        raise ValueError("number of terms")
    return tuple(result)


def value(expr, x):
    return sum(coefficient * scale * prod(x[i] for i in names)
               for coefficient, names, scale in terms(expr))


def revise(program, previous, item, treatment):
    visible, selected, results = item
    updated = list(previous)
    if treatment == "skip":
        return previous
    if treatment not in ("full", "tied", "unflagged"):
        raise ValueError("unknown feedback view")
    for key in visible:
        did = key == selected
        margin = results[key] - results[0]
        comparison = results[key] - results[0 if did else selected]
        if treatment == "tied":
            margin = comparison = 0
        flag = (-1000 if did and margin < 0 else
                1000 if not did and comparison > 0 else 0)
        features = dict(visible[key])
        features.update(m=previous[key-1], n=previous[2-key],
                        y=round_unit(margin, 27720), j=round_unit(comparison, 27720),
                        w=1000 * did, e=0 if treatment == "unflagged" else flag,
                        l=1000 * ((margin > 0) - (margin < 0)))
        updated[key-1] = round_unit(value(program["update"], features), 100_000_000)
    return tuple(updated)


def gate(program, state, current):
    winner = best = 0
    for index, field in enumerate(("install", "restore"), start=1):
        if index in current:
            data = dict(current[index], m=state[index-1], n=state[2-index])
            utility = value(program[field], data)
            if utility > best:
                best, winner = utility, index
    return winner


def evaluate(program, history, current):
    """Re-evaluate the whole prefix independently under each intervention."""
    if not 1 <= len(history) <= 4:
        raise ValueError("non-empty prefix followed by one decision required")
    results = []
    for version in ("full", "tied", "unflagged", "skip", "empty"):
        memory = (0, 0)
        if version != "empty":
            for k, item in enumerate(history):
                mode = version if k == len(history)-1 else "full"
                memory = revise(program, memory, item, mode)
        results.append((gate(program, memory, current), *memory))
    return tuple(results)
