"""Independent, exact interpreter of complete admission and retention scores."""

from fractions import Fraction as Q
from operator import add, mul, sub


ZERO = Q()
_BINARY = {"add": add, "sub": sub, "mul": mul, "min": min, "max": max,
           "div": lambda x, y: x/y if abs(y)*1_000_000 >= 1 else ZERO}


def _evaluate(tree, env):
    """Evaluate a bounded data tree, validating both sides of each conditional."""
    remaining = 48

    def visit(node, depth):
        nonlocal remaining
        remaining -= 1
        if depth > 8 or remaining < 0:
            raise ValueError("Expression size or depth")
        if type(node) is str and node in env:
            return env[node]
        if type(node) in (int, float) and -8 <= node <= 8:
            value = Q(str(node))
            if 1_000_000 % value.denominator:
                raise ValueError("Constant precision")
            return value
        if type(node) is not list or not node or type(node[0]) is not str:
            raise ValueError("Expression node")
        op = node[0]
        if op == "ifpos" and len(node) == 4:
            test, yes, no = (visit(v, depth+1) for v in node[1:])
            return yes if test > 0 else no
        if op == "abs" and len(node) == 2:
            return abs(visit(node[1], depth+1))
        if op not in _BINARY or len(node) != 3:
            raise ValueError("Unknown operation or arity")
        result = _BINARY[op](visit(node[1], depth+1), visit(node[2], depth+1))
        return min(Q(32), max(Q(-32), result))

    return visit(tree, 1)


def _features(u, d, pairs):
    count = len(pairs)
    scale = (abs(u) + d + sum(abs(value) for value, _ in pairs)) / (count + 1)
    if not scale:
        scale = Q(1)

    def normalize(value):
        return min(Q(8), max(Q(-8), value / scale))

    values = [(normalize(target), taken) for target, taken in pairs]
    denominator = count or 1
    return dict(
        u=normalize(u), d=normalize(d), n=Q(min(count, 32)),
        avg=sum((v for v, _ in values), ZERO) / denominator,
        mag=sum((abs(v) for v, _ in values), ZERO) / denominator,
        under=sum((v for v, taken in values if not taken and v > 0), ZERO) / denominator,
        over=sum((-v for v, taken in values if taken and v < 0), ZERO) / denominator,
        rate=Q(sum(taken for _, taken in values), denominator),
        last=values[-1][0] if count else ZERO,
    )


def decide(program, history, x, y, b):
    """Return entry and forced continuation, even when entry was refused.

    Only completed earlier cases belong in history. The forced continuation
    stored at the time determines the value of trying a previously refused offer.
    """
    if type(program) is not dict or set(program) != {"entry", "keep"}:
        raise ValueError("Expected an entry/keep program")
    if type(history) is not tuple or any(type(v) is not Q for v in (x, y, b)):
        raise ValueError("Expected a tuple history and exact signals")
    entry, keep = [], []
    early = x + y > 0
    for row in history:
        if (type(row) is not tuple or len(row) != 5 or
                any(type(flag) is not bool for flag in row[:3]) or
                any(type(v) is not Q for v in row[3:])):
            raise ValueError("Invalid history observation")
        signal, tried, held, trial, audit = row
        if signal == early:
            entry.append(((trial + audit*held)/2, tried))
            if (trial > 0) == (b > 0):
                keep.append((audit, held))
    d = abs(x-y)/2
    entry_env = _features((x+y)/2, d, entry)
    keep_env = _features((x+y+b)/3, d, keep)
    # Each tree is a complete score. The prior is available only as variable u.
    return _evaluate(program["entry"], entry_env) > 0, _evaluate(program["keep"], keep_env) > 0
