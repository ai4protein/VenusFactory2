"""Independent exact replay of a validated three-way approval rule."""

from fractions import Fraction
from operator import add, mul, sub


_SCALE = 1_000_000


def _winner(losses):
    if len(losses) != 3 or any(type(v) is not int or not 0 <= v <= _SCALE for v in losses):
        raise ValueError("Expected three integer losses on the millionth grid")
    return min(range(3), key=losses.__getitem__)


def measures(screen, history):
    """Summarize completed cases, conditioning on the original screen winner."""
    w = _winner(screen)
    h, a, r = (Fraction(value, _SCALE) for value in screen)
    fields = dict(h=h, a=a, r=r, x=h - a, y=h - r, w=Fraction(w))
    matches = 0
    count = 0
    # Sum in integer ticks. Each matched case contributes to the denominator,
    # including zero penalties and opportunities that end in a tie.
    totals = {head + tail: 0 for head in "mbguef" for tail in "ar"}
    for earlier, audit in history:
        selected = _winner(earlier)
        _winner(audit)
        count += 1
        matches += selected == w
        for index, suffix in ((1, "a"), (2, "r")):
            gain = audit[0] - audit[index]
            change = gain - (earlier[0] - earlier[index])
            totals["g" + suffix] += gain
            totals["u" + suffix] += change
            if selected != w:
                continue
            totals["m" + suffix] += gain
            totals["b" + suffix] += change
            if selected == index:
                totals["e" + suffix] += max(0, -gain)
            else:
                totals["f" + suffix] += max(0, audit[selected] - audit[index])
    fields["n"] = Fraction(matches)
    for key, value in totals.items():
        denominator = count if key[0] in "gu" else matches
        fields[key] = Fraction(value, _SCALE * denominator) if denominator else Fraction()
    return fields


def _divide(left, right):
    if abs(right) * _SCALE < 1:
        return Fraction()
    return left / right


_OPERATORS = {"add": add, "sub": sub, "mul": mul, "div": _divide, "min": min, "max": max}


def _score(tree, features):
    if isinstance(tree, str):
        return features[tree]
    if type(tree) in (int, float):
        return Fraction(str(tree))
    op, expr, *rest = tree
    left = _score(expr, features)
    if op == "abs":
        return abs(left)
    if op == "ifpos":
        return _score(rest[0] if left > 0 else rest[1], features)
    value = _OPERATORS[op](left, _score(rest[0], features))
    return min(Fraction(32), max(Fraction(-32), value))


def choice(data, screen, history):
    """Return 0 for hold, 1 for adopt or 2 for revert. Earlier ties win."""
    values = measures(screen, history)
    scores = [Fraction(), _score(data["adopt"], values), _score(data["revert"], values)]
    return scores.index(max(scores))
