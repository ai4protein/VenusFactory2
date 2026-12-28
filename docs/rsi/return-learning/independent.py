"""Exact, in-memory reference for the return decision and its delayed feedback."""

from fractions import Fraction as F


def _eval(tree, values):
    if isinstance(tree, str):
        return values[tree]
    if type(tree) in (int, float):
        return F(str(tree))
    op, *args = tree
    left = _eval(args[0], values)
    if op == "abs":
        return abs(left)
    if op == "ifpos":
        return _eval(args[1 if left > 0 else 2], values)
    right = _eval(args[1], values)
    if op == "add":
        answer = left + right
    elif op == "sub":
        answer = left - right
    elif op == "mul":
        answer = left * right
    elif op == "div":
        answer = F(0) if abs(right) * 1000000 < 1 else left / right
    elif op == "min":
        answer = min(left, right)
    elif op == "max":
        answer = max(left, right)
    else:
        raise ValueError("Unknown binary operation")
    return max(F(-32), min(F(32), answer))


def _loss(p, hits):
    """Sum over three observations, in units of 1/14400."""
    return 3 * p * p + hits * (14400 - 240 * p)


def _memory(records):
    n = len(records)
    scale = 43200 * (n or 1)
    return {
        "n": F(n),
        "m": F(sum(g for d, g, z, restored in records), scale),
        "bias": F(sum(g - d for d, g, z, restored in records), scale),
        "rate": F(sum(z for d, g, z, restored in records), 3 * (n or 1)),
        "miss": F(sum(g for d, g, z, restored in records
                      if not restored and g > 0), scale),
        "wrong": F(sum(-g for d, g, z, restored in records
                       if restored and g < 0), scale),
    }


def _count(x):
    if type(x) is not int or not 0 <= x <= 3:
        raise ValueError("Expected an integer count from 0 to 3")
    return x


def independent(program, support, targets, fixed="own"):
    """Replay ordered support once. Every target uses the same frozen history.

    Inputs are validated JSON expressions and rows of four counts. Predictions
    are in ticks of 1/120. Both d and loss are mean Brier scores times 43200.
    The expression language always sees unscaled probabilities and scores.
    """
    if fixed not in ("own", "recent", "shrink"):
        raise ValueError("Unknown offer mode")
    history = {False: [], True: []}

    def decide(row):
        x, y, t = (_count(row[j]) for j in range(3))
        r, c = 24 * (x + 1), 15 * (x + y + 1)
        inputs = dict(x=F(x, 3), y=F(y, 3), r=F(r, 120), c=F(c, 120))
        if fixed == "own":
            raw = _eval(program["offer"], inputs)
            q = int(max(0, min(1, raw)) * 120 + F(1, 2))
        elif fixed == "recent":
            q = 24 * (y + 1)
        else:
            q = 12 * (x + y + 2)
        b = q if _loss(q, t) < _loss(c, t) else c
        d = _loss(b, t) - _loss(r, t)
        stats = _memory(history[d > 0])
        inputs.update(stats, q=F(q, 120), t=F(t, 3), b=F(b, 120), d=F(d, 43200))
        score = _eval(program["restore"], inputs)
        restore = score > 0
        return dict(r=r, c=c, q=q, b=b, d=d, score=score, restore=restore,
                    prediction=r if restore else b, n=int(stats["n"]),
                    miss=stats["miss"], wrong=stats["wrong"])

    for i, row in enumerate(support):
        if i >= 32:
            raise ValueError("At most 32 support rows are allowed")
        vote = decide(row)
        z = _count(row[3])
        g = _loss(vote["b"], z) - _loss(vote["r"], z)
        history[vote["d"] > 0].append((vote["d"], g, z, vote["restore"]))

    result = []
    for row in targets:
        vote = decide(row)
        vote["loss"] = _loss(vote["prediction"], _count(row[3]))
        result.append(vote)
    return result
