"""Independent, standard-library replay of a single numerical calibration task.

Inputs are integer lists or tuples. Array callers can also supply int64 arrays.
Edits use nearest-even quantization. Each period's Brier improvement is rounded
once, after adding the three stratum contributions, with half units away from zero.
"""
from numbers import Integral
from operator import add, mul, neg, sub


_INPUTS = {"edit": set("dmnNuvk"), "trial": set("as"), "keep": set("asbt")}
_OPS = {
    "pos": (3, lambda x, y, z: y if x > 0 else z),
    "div": (2, lambda x, y: 0.0 if abs(y) < 1e-9 else x/y),
    "abs": (1, abs), "neg": (1, neg),
    "add": (2, add), "sub": (2, sub), "mul": (2, mul),
    "max": (2, max), "min": (2, min),
}


def _program(program):
    """Compile bounded prefix trees to postorder stack instructions."""
    if type(program) is not dict or program.keys() != _INPUTS.keys():
        raise ValueError("Expected edit, trial and keep")
    plans = {}
    for stage, allowed in _INPUTS.items():
        pending = [(program[stage], 1)]
        code = []
        nodes = 0
        while pending:
            item, depth = pending.pop()
            if depth == 0:
                code.append(_OPS[item])
                continue
            nodes += 1
            if nodes > 47 or depth > 10:
                raise ValueError("Expression budget exceeded")
            if type(item) is str and item in allowed:
                code.append(item)
            elif type(item) in (int, float) and -1000 <= item <= 1000:
                code.append(float(item))
            elif (type(item) is list and item and type(item[0]) is str
                  and item[0] in _OPS and len(item) == _OPS[item[0]][0]+1):
                pending.append((item[0], 0))
                pending.extend((child, depth+1) for child in reversed(item[1:]))
            else:
                raise ValueError("Invalid expression in "+stage)
        plans[stage] = code
    return plans


def _score(code, fields):
    stack = []
    for instruction in code:
        if type(instruction) is tuple:
            width, op = instruction
            result = op(*stack[-width:])
            del stack[-width:]
            stack.append(min(1e6, max(-1e6, result)))
        else:
            stack.append(fields[instruction] if type(instruction) is str else instruction)
    return stack[0]


def _items(values, length):
    if hasattr(values, "tolist") and str(getattr(values, "dtype", "")) == "int64":
        values = values.tolist()
    if type(values) not in (list, tuple) or len(values) != length:
        raise ValueError("Malformed input dimensions")
    return values


def _pair(values, limit):
    pair = _items(values, 2)
    result = []
    for value in pair:
        if (type(value) is not int and
                (isinstance(value, bool) or not isinstance(value, Integral))):
            raise ValueError("Expected integer")
        number = int(value)
        if abs(number) > limit:
            raise ValueError("Integer exceeds scale")
        result.append(number)
    return result


def _ab(pair):
    left, right = _pair(pair, 10**10)
    return (left+right)/200000., abs(left-right)/200000.


def admit(program, early):
    """First decision, using only A1 and A2."""
    a, s = _ab(early)
    return _score(_program(program)["trial"], dict(a=a, s=s)) > 0


def retain(program, early, trial):
    """Continuation if admitted, including a counterfactual forced admission."""
    a, s = _ab(early)
    b, t = _ab(trial)
    return _score(_program(program)["keep"], dict(a=a, s=s, b=b, t=t)) > 0


def _decision(plans, early, trial):
    a, s = _ab(early)
    b, t = _ab(trial)
    if _score(plans["trial"], dict(a=a, s=s)) <= 0:
        return 0
    return 2 if _score(plans["keep"], dict(a=a, s=s, b=b, t=t)) > 0 else 1


def decide(program, early, trial):
    """0 refuses, 1 withdraws after trial and 2 keeps the edit."""
    return _decision(_program(program), early, trial)


def _best(linear, quadratic):
    if quadratic == 0:
        return 0.
    return max(-2., min(2., linear/(2*quadratic)))


def _edits(plan, first, second):
    total = [sum(values) for values in zip(*first, *second)]
    common = _best(*total)
    result = []
    for k, (x, y) in enumerate(zip(first, second)):
        q = x[1]+y[1]
        if not q:
            result.append(0)
            continue
        features = dict(d=_best(x[0]+y[0], q), m=common, n=q*5e-7, N=total[1]*5e-7,
                        u=_best(*x), v=_best(*y), k=float(k))
        raw = _score(plan, features)
        result.append(round(10000*min(1., max(-1., raw))))
    return result


def _gain(edits, period):
    numerator = sum(d*(10000*linear - d*quadratic)
                    for d, (linear, quadratic) in zip(edits, period))
    whole, fraction = divmod(abs(numerator), 10**8)
    rounded = whole + int(2*fraction >= 10**8)
    return -rounded if numerator < 0 else rounded


def evaluate(program, row):
    """Return (three edits, six gains, action, realized B plus C utility)."""
    plans = _program(program)
    periods = []
    for period in _items(row, 8):
        values = [_pair(pair, 10**9) for pair in _items(period, 3)]
        if any(q < 0 for _, q in values):
            raise ValueError("Negative quadratic term")
        periods.append(values)
    edits = _edits(plans["edit"], periods[0], periods[1])
    gains = [_gain(edits, period) for period in periods[2:]]
    action = _decision(plans, gains[:2], gains[2:4])
    return edits, gains, action, sum(gains[2:2+2*action])
