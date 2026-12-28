"""Replay frozen JSON rules on four calibration journals and independent targets.

This standalone scorer uses the integer Brier units of catalog-review/independent.py.
The caller supplies a previously validated rule. No files or services are used.
"""
from fractions import Fraction as F
from operator import add, mul, sub


_BINARY = {"add": add, "sub": sub, "mul": mul, "min": min, "max": max}


def _value(expr, fields):
    if isinstance(expr, str):
        return fields[expr]
    if type(expr) in (int, float):
        return F(str(expr))
    op, *args = expr
    x = _value(args[0], fields)
    if op == "ifpos":
        return _value(args[1 if x > 0 else 2], fields)
    if op == "abs":
        return abs(x)
    y = _value(args[1], fields)
    if op == "div":
        z = F() if abs(y)*1_000_000 < 1 else x/y
    else:
        z = _BINARY[op](x, y)
    return max(F(-32), min(F(32), z))


def _row(raw):
    if len(raw) != 4 or any(type(x) is not int or not 0 <= x <= 3 for x in raw):
        raise ValueError("Expected four counts in [0, 3]")
    k, h0, h1, h2 = raw
    # Forecasts in twentieths. Each window gap is 1200 times mean Brier gain.
    q = 4*(k+1)
    s, t, z = ((q-5)*(40*h-3*(q+5)) for h in (h0, h1, h2))
    # The width is half the forecast separation, expressed in 2400ths.
    return s, 60*abs(q-5), t, z


def _vote(expr, history, s, width, t=None):
    # Use 2400ths throughout the normalization. Raw deltas stay in Brier units.
    prior = 2*s if t is None else F(2*(2*s+t), 3)
    n = len(history)
    scale = F(abs(prior)+width+sum(abs(v) for v, _ in history), n+1)
    # With at most four observations every normalized magnitude is at most 5.
    values = [(v/scale, used) for v, used in history]
    m = n or 1
    fields = dict(u=prior/scale, d=width/scale, n=F(n),
                  avg=sum((x for x, _ in values), F())/m,
                  mag=sum((abs(x) for x, _ in values), F())/m,
                  last=values[-1][0] if n else F(),
                  rate=F(sum(a for _, a in values), m),
                  under=sum((x for x, a in values if not a and x > 0), F())/m,
                  over=sum((-x for x, a in values if a and x < 0), F())/m)
    if t is not None:
        fields.update(prefix_delta=F(s, 1200), trial_delta=F(t, 1200))
    return _value(expr, fields) > 0


def _replay(rule, support, targets):
    entry = {False: [], True: []}
    keep = {(s, t): [] for s in entry for t in entry}

    def decide(s, width, t):
        a = _vote(rule["entry"], entry[s > 0], s, width)
        b = _vote(rule["keep"], keep[s > 0, t > 0], s, width, t)
        return a, b

    for s, width, t, z in support:
        a, b = decide(s, width, t)
        # Even a refused trial has a forced vote and two observed outcomes.
        entry[s > 0].append((t+b*z, a))
        keep[s > 0, t > 0].append((2*z, b))
    cache = {}
    for key in targets:
        if key not in cache:
            cache[key] = decide(*key)
        yield cache[key]


def independent(rule, support, targets):
    """Return votes in cold, full, omit-0 through omit-3 order for each target.

    Losses are exact mean per-paper Brier scores times 1000 for refusal,
    withdrawal and retention respectively. The last two windows are scored.
    """
    if len(support) != 4:
        raise ValueError("Expected four ordered calibration rows")
    examples = [_row(r) for r in support]
    inputs, results = [], []
    for raw in targets:
        s, width, t, z = _row(raw)
        inputs.append((s, width, t))
        # At 1/4 each three-paper window costs 75 + 200*hits in 1200ths.
        base = 150+200*(raw[2]+raw[3])
        loss = [F(v*1000, 2400) for v in (base, base-t, base-t-z)]
        results.append(dict(entry=[], keep=[], loss=loss))
    histories = [[], examples]+[examples[:i]+examples[i+1:] for i in range(4)]
    for history in histories:
        for result, (a, b) in zip(results, _replay(rule, history, inputs), strict=True):
            result["entry"].append(a)
            result["keep"].append(b)
    return results
