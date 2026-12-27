"""Bounded, data-only corrections to the entry and continuation priors."""
from decimal import Decimal, InvalidOperation
from fractions import Fraction as Q
import json

START = '{"entry":0,"keep":0}'
FIELDS = ("u", "d", "n", "avg", "mag", "under", "over", "rate", "last")
OPS = dict(add=2, sub=2, mul=2, div=2, min=2, max=2, abs=1, ifpos=3)
EPSILON = Q(1, 1_000_000)
INPUT_BITS = 4096
INTERMEDIATE_BITS = 1 << 22


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate key")
    return obj


def _number(text):
    # Check the JSON token before any rounding or expansion of its exponent.
    try:
        x = Decimal(text)
    except InvalidOperation as exc:
        raise ValueError("constant") from exc
    if not x.is_finite() or not -8 <= x <= 8:
        raise ValueError("constant range")
    if not x:
        return 0
    _, digits, exponent = x.as_tuple()
    places = -exponent
    for digit in reversed(digits):
        if digit:
            break
        places -= 1
    if places > 6:
        raise ValueError("constant precision")
    return int(x) if places <= 0 else float(x)


def _compile(tree):
    """Validate both branches, including unreachable nodes in caller-supplied trees."""
    count = 0

    def visit(node, depth):
        nonlocal count
        count += 1
        if depth > 8 or count > 48:
            raise ValueError("tree size or depth")
        if type(node) is str and node in FIELDS:
            return node
        if type(node) in (int, float) and -8 <= node <= 8:
            value = Q(str(node))
            if 1_000_000 % value.denominator:
                raise ValueError("constant precision")
            return value
        if (type(node) is not list or not node or type(node[0]) is not str
                or OPS.get(node[0]) != len(node)-1):
            raise ValueError("expression")
        return (node[0], *(visit(child, depth+1) for child in node[1:]))

    return visit(tree, 1)


def parse(program: str) -> dict:
    if type(program) is not str or not 0 < len(program) <= 8000:
        raise ValueError("program length")
    try:
        obj = json.loads(program, object_pairs_hook=_unique,
                         parse_int=_number, parse_float=_number, parse_constant=_number)
    except RecursionError as exc:
        raise ValueError("nested input") from exc
    if type(obj) is not dict or set(obj) != {"entry", "keep"}:
        raise ValueError("program schema")
    for tree in obj.values():
        _compile(tree)
    return obj


def _check(value, limit=INTERMEDIATE_BITS):
    if (type(value) is not Q or value.numerator.bit_length() > limit
            or value.denominator.bit_length() > limit):
        raise ValueError("expected a bounded Fraction")
    return value


def _clip(x, bound):
    _check(x)
    return Q(-bound) if x < -bound else Q(bound) if x > bound else x


def _compute(tree, env):
    if type(tree) is str:
        return env[tree]
    if type(tree) is Q:
        return tree
    op = tree[0]
    x = _compute(tree[1], env)
    if op == "ifpos":
        return _compute(tree[2] if x > 0 else tree[3], env)
    if op == "abs":
        return abs(x)
    y = _compute(tree[2], env)
    if op == "add":
        value = x+y
    elif op == "sub":
        value = x-y
    elif op == "mul":
        value = x*y
    elif op == "div":
        value = x/y if abs(y) >= EPSILON else Q()
    elif op == "min":
        value = min(x, y)
    elif op == "max":
        value = max(x, y)
    else:
        raise ValueError("operator")
    return _clip(value, 32)


def _context(u, d, observations):
    _check(u, INPUT_BITS)
    if _check(d, INPUT_BITS) < 0 or type(observations) is not tuple:
        raise ValueError("spread or observations")
    total = Q()
    for row in observations:
        if type(row) is not tuple or len(row) != 2 or type(row[1]) is not bool:
            raise ValueError("observation")
        total = _check(total + abs(_check(row[0], INPUT_BITS)))
    if not total:
        return None
    count = len(observations)
    scale = _check(total/count)
    avg = mag = under = over = Q()
    selected = 0
    for target, chosen in observations:
        last = _clip(target/scale, 8)
        avg = _check(avg + last)
        mag = _check(mag + abs(last))
        if chosen:
            selected += 1
            if last < 0:
                over = _check(over - last)
        elif last > 0:
            under = _check(under + last)
    return dict(u=_clip(u/scale, 8), d=_clip(d/scale, 8), n=Q(min(count, 32)),
                avg=_check(avg/count), mag=_check(mag/count), under=_check(under/count),
                over=_check(over/count), rate=Q(selected, count), last=last)


def decide(tree, u: Q, d: Q, observations: tuple[tuple[Q, bool], ...]) -> bool:
    """Use same-group past targets in path order. A tied corrected score declines."""
    expression = _compile(tree)
    env = _context(u, d, observations)
    if env is None:
        return u > 0
    return _check(env["u"] + _clip(_compute(expression, env), 4)) > 0
