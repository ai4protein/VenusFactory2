"""Pure, in-memory replay of two-stage decisions on bibliographic estimates.

Use a fresh State(program) for each four-offer panel, and a separate State()
for the sequence of single rule offers. All observations are exact Fractions.
An example of one step in the latter sequence is

    entry = state.begin(((x, y),), proposal=Rule.parse(text))
    trial = entry.trial((b,))
    state = trial.finish((c,))

Entry.admit is fixed before b. Trial.forced (including refused offers) and
Trial.actions are fixed before c. Only the returned state contains the new
history. Missing deliveries use state.failed(). The caller controls which
branch of an immutable replay to retain. No deployment or persistence occurs.

Only retention expressions can use prefix_delta (the mean of the initial
pair) and trial_delta (the subsequent observed trial difference). Both
are clipped to [-8, 8] without rescaling. The audit is never an input.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from fractions import Fraction
import json


_NAMES = ("u", "d", "n", "avg", "mag", "under", "over", "rate", "last")
_KEEP_ONLY = ("prefix_delta", "trial_delta")
_ARITY = {"abs": 1, "ifpos": 3, "add": 2, "sub": 2, "mul": 2, "div": 2, "min": 2, "max": 2}
_ZERO = Fraction()
_EPS = Fraction(1, 1_000_000)
_Tree = Fraction | str | tuple


def _literal(token):
    # Inspect the original numeric token before float rounding or exponent expansion.
    try:
        value = Decimal(token)
    except InvalidOperation as exc:
        raise ValueError("invalid number") from exc
    if not value.is_finite() or value.copy_abs() > 8:
        raise ValueError("invalid constant")
    if not value:
        return 0
    _, digits, power = value.as_tuple()
    for digit in reversed(digits):
        if digit:
            break
        power += 1
    if power < -6:
        raise ValueError("at most six decimal places")
    return int(value) if power >= 0 else float(value)


def _unique(items):
    data = dict(items)
    if len(data) != len(items):
        raise ValueError("duplicate key")
    return data


def _freeze(node, depth=1, remaining=48, *, retention=False):
    if depth > 8 or remaining < 1:
        raise ValueError("tree exceeds depth or size limit")
    remaining -= 1
    if type(node) is str and (node in _NAMES or (retention and node in _KEEP_ONLY)):
        return node, remaining
    if type(node) in (int, float) and -8 <= node <= 8:
        value = Fraction(str(node))
        if 1_000_000 % value.denominator:
            raise ValueError("at most six decimal places")
        return value, remaining
    if (type(node) is not list or not node or type(node[0]) is not str
            or _ARITY.get(node[0]) != len(node) - 1):
        raise ValueError("invalid expression")
    children = []
    for child in node[1:]:
        subtree, remaining = _freeze(child, depth + 1, remaining, retention=retention)
        children.append(subtree)
    return (node[0], *children), remaining


def _data(node):
    if type(node) is tuple:
        return [node[0], *(_data(child) for child in node[1:])]
    if type(node) is Fraction:
        return int(node) if node.denominator == 1 else float(node)
    return node


@dataclass(frozen=True, slots=True, init=False)
class Rule:
    """Two complete score trees. Input is JSON data, with no executable nodes."""

    entry: _Tree
    keep: _Tree

    def __init__(self, data: dict):
        if (type(data) is not dict or len(data) != 2
                or any(type(k) is not str for k in data) or set(data) != {"entry", "keep"}):
            raise ValueError("expected entry and keep")
        entry, _ = _freeze(data["entry"])
        keep, _ = _freeze(data["keep"], retention=True)
        object.__setattr__(self, "entry", entry)
        object.__setattr__(self, "keep", keep)

    @classmethod
    def parse(cls, text: str) -> Rule:
        if type(text) is not str or not 0 < len(text) <= 8000:
            raise ValueError("invalid rule text")
        try:
            data = json.loads(text, object_pairs_hook=_unique, parse_int=_literal,
                              parse_float=_literal, parse_constant=_literal)
        except RecursionError as exc:
            raise ValueError("excessive nesting") from exc
        return cls(data)

    def to_data(self) -> dict:
        """Return an independent copy suitable for JSON serialization."""
        return {"entry": _data(self.entry), "keep": _data(self.keep)}


START = Rule({stage: ["add", "u", ["mul", "n", "avg"]] for stage in ("entry", "keep")})


def _bounded(value, bits=1 << 22):
    if (type(value) is not Fraction or value.numerator.bit_length() > bits
            or value.denominator.bit_length() > bits):
        raise ValueError("expected a bounded Fraction")
    return value


def _vector(values, length):
    if type(values) is not tuple or len(values) != length:
        raise ValueError("incorrect tuple shape")
    for value in values:
        _bounded(value, 4096)


def _clip(value, bound):
    return max(Fraction(-bound), min(Fraction(bound), _bounded(value)))


def _evaluate(node, fields):
    if type(node) is Fraction:
        return node
    if type(node) is str:
        return fields[node]
    op = node[0]
    left = _evaluate(node[1], fields)
    if op == "ifpos":
        return _evaluate(node[2 if left > 0 else 3], fields)
    if op == "abs":
        return abs(left)
    right = _evaluate(node[2], fields)
    if op == "add":
        value = left + right
    elif op == "sub":
        value = left - right
    elif op == "mul":
        value = left * right
    elif op == "div":
        value = _ZERO if abs(right) < _EPS else left / right
    elif op == "min":
        value = min(left, right)
    elif op == "max":
        value = max(left, right)
    else:
        raise ValueError("unknown operation")
    return _clip(value, 32)


def _positive(tree, history, x, y, b=None):
    prior = (x + y) / 2 if b is None else (x + y + b) / 3
    spread = abs(x - y) / 2
    pairs = []
    total = abs(prior) + spread
    for row in history:
        if row.early != (x + y > 0):
            continue
        if b is None:
            target, chosen = row.target, row.tried
        elif (row.b > 0) == (b > 0):
            target, chosen = row.c, row.continuation
        else:
            continue
        total = _bounded(total + abs(target))
        pairs.append((target, chosen))

    count = len(pairs)
    scale = total / (count + 1) or Fraction(1)
    fields = dict.fromkeys(_NAMES, _ZERO)
    fields.update(u=_clip(prior / scale, 8), d=_clip(spread / scale, 8),
                  n=Fraction(min(count, 32)))
    for target, chosen in pairs:
        z = _clip(target / scale, 8)
        fields["last"] = z
        for name, value in (("avg", z), ("mag", abs(z)), ("rate", Fraction(chosen)),
                            ("under", max(_ZERO, z) if not chosen else _ZERO),
                            ("over", max(_ZERO, -z) if chosen else _ZERO)):
            fields[name] = _bounded(fields[name] + value / count)
    if b is not None:
        # Preserve order even when the signed sum cancels. Keep the existing
        # normalized features unchanged for backwards-compatible replay.
        fields.update(prefix_delta=_clip((x + y) / 2, 8), trial_delta=_clip(b, 8))
    return _evaluate(tree, fields) > 0


def _action(tried, continuation):
    return "R" if not tried else "A" if continuation else "W"


@dataclass(frozen=True, slots=True)
class Outcome:
    """A completed opportunity, including its forecast under a forced trial."""

    early: bool
    tried: bool
    continuation: bool
    b: Fraction
    c: Fraction

    @property
    def action(self):
        return _action(self.tried, self.continuation)

    @property
    def target(self):
        return (self.b + self.c * self.continuation) / 2

    @property
    def gain(self):
        return self.target if self.tried else _ZERO

    def costs(self, hindsight=False):
        """Missed entry, harmful entry, early withdrawal, harmful retention.

        Only the hindsight decomposition is additive. Default entry costs
        condition on the continuation forecast sealed before the audit.
        """
        if type(hindsight) is not bool:
            raise ValueError("expected a boolean")
        value = (self.b + max(_ZERO, self.c)) / 2 if hindsight else self.target
        return (max(_ZERO, value) if not self.tried else _ZERO,
                max(_ZERO, -value) if self.tried else _ZERO,
                max(_ZERO, self.c) / 2 if self.action == "W" else _ZERO,
                max(_ZERO, -self.c) / 2 if self.action == "A" else _ZERO)


@dataclass(frozen=True, slots=True, init=False)
class State:
    """Start empty. Each completed batch fixes the width for this history."""

    program: Rule
    history: tuple[Outcome, ...]
    _width: int

    def __init__(self, program: Rule | dict = START):
        object.__setattr__(self, "program", program if type(program) is Rule else Rule(program))
        object.__setattr__(self, "history", ())
        object.__setattr__(self, "_width", 0)

    def begin(self, signals, *, proposal: Rule | dict | None = None) -> Entry:
        """Seal the incumbent's entry votes. Bind a successor only for a single offer."""
        if proposal is not None and type(proposal) is not Rule:
            proposal = Rule(proposal)
        return Entry(self, signals, proposal)

    def failed(self) -> State:
        """An undelivered proposal contributes no observation."""
        return self


@dataclass(frozen=True, slots=True)
class Entry:
    state: State
    signals: tuple[tuple[Fraction, Fraction], ...]
    proposal: Rule | None
    admit: tuple[bool, ...] = field(init=False)

    def __post_init__(self):
        if (type(self.state) is not State or type(self.signals) is not tuple
                or len(self.signals) not in (1, 4) or self.state._width not in (0, len(self.signals))):
            raise ValueError("expected one or four signal pairs in a separate history")
        if self.proposal is not None and (type(self.proposal) is not Rule or len(self.signals) != 1):
            raise ValueError("only a single offer can replace the rule")
        for pair in self.signals:
            _vector(pair, 2)
        votes = tuple(_positive(self.state.program.entry, self.state.history, x, y)
                      for x, y in self.signals)
        object.__setattr__(self, "admit", votes)

    def trial(self, b: tuple[Fraction, ...]) -> Trial:
        return Trial(self, b)


@dataclass(frozen=True, slots=True)
class Trial:
    entry: Entry
    b: tuple[Fraction, ...]
    forced: tuple[bool, ...] = field(init=False)
    actions: tuple[str, ...] = field(init=False)

    def __post_init__(self):
        if type(self.entry) is not Entry:
            raise ValueError("expected a sealed entry")
        _vector(self.b, len(self.entry.signals))
        state = self.entry.state
        keep = tuple(_positive(state.program.keep, state.history, x, y, value)
                     for (x, y), value in zip(self.entry.signals, self.b, strict=True))
        actions = tuple(_action(a, k) for a, k in zip(self.entry.admit, keep, strict=True))
        object.__setattr__(self, "forced", keep)
        object.__setattr__(self, "actions", actions)

    def finish(self, c: tuple[Fraction, ...]) -> State:
        """Append the entire batch atomically. Audits cannot affect sealed decisions."""
        _vector(c, len(self.b))
        rows = tuple(Outcome(x + y > 0, tried, keep, value, audit)
                     for (x, y), tried, keep, value, audit in
                     zip(self.entry.signals, self.entry.admit, self.forced, self.b, c, strict=True))
        parent = self.entry.state
        replace = self.entry.proposal is not None and self.actions == ("A",)
        result = State(self.entry.proposal if replace else parent.program)
        object.__setattr__(result, "_width", len(rows))
        object.__setattr__(result, "history", parent.history + rows)
        return result
