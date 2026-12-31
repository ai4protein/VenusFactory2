"""Offline audit allocation and reversible control for bibliographic retrieval.

Every observable is numeric. The program language admits sums of bounded
monomials. It has no names for files, operations, providers or live settings.
Scores and credit use fixed-point arithmetic so ties can be replayed.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import re

UNIT = 1_000
DEN = 27_720
RECIPROCAL = (0, *(DEN // r for r in range(1, 13)))
FEATURE = "abcdefghijkl"
PROBE = "txhduvwzirc"
VIEW = "gsbfptxhdqrcokmna"
CREDIT = VIEW + "ylewj"
NAMES = {
    "rank": FEATURE,
    "probe": PROBE,
    "install": VIEW,
    "restore": VIEW,
    "update": CREDIT,
    "select": CREDIT,
}
FIELDS = tuple(NAMES)
START = {
    "rank": "35b 25d 20g 10i 10k",
    "probe": "1t 1u 1x 1v",
    "install": "100g 10f 8m -1",
    "restore": "100g 10f 8m -2",
    "update": "60m 40y",
    "select": "100ee 100jj",
}
_TOKEN = re.compile(r"(-?(?:[1-9][0-9]{0,2}|0))([a-z]{0,2})")


def _check(ok):
    if not ok:
        raise ValueError("invalid offline audit program or observation")


def scaled(num: int, den: int) -> int:
    """Nearest thousandth, halfway away from zero. Clip to the signed unit interval."""
    _check(type(num) is int and type(den) is int and den > 0)
    v = min(UNIT, (2 * abs(num) * UNIT + den) // (2 * den))
    return -v if num < 0 else v


def sign(x: int) -> int:
    return UNIT if x > 0 else -UNIT if x < 0 else 0


@dataclass(frozen=True, slots=True)
class Polynomial:
    field: str
    terms: tuple[tuple[int, str], ...]

    def __post_init__(self):
        _check(type(self.field) is str and self.field in NAMES)
        _check(type(self.terms) is tuple and 0 < len(self.terms) <= 16)
        seen = set()
        for term in self.terms:
            _check(type(term) is tuple and len(term) == 2)
            w, factors = term
            _check(type(w) is int and abs(w) <= 999)
            _check(type(factors) is str and len(factors) <= 2)
            _check(set(factors) <= set(NAMES[self.field]))
            _check(factors == "".join(sorted(factors)) and factors not in seen)
            _check(w != 0 or (not factors and len(self.terms) == 1))
            _check(self.field != "rank" or bool(factors))
            seen.add(factors)
        _check(self.terms == tuple(sorted(self.terms, key=lambda t: t[1])))

    @classmethod
    def parse(cls, field: str, text: str) -> Polynomial:
        _check(type(text) is str and 0 < len(text) <= 200 and text.isascii())
        parts = text.split()
        _check(0 < len(parts) <= 16)
        terms = []
        for token in parts:
            m = _TOKEN.fullmatch(token)
            _check(m is not None)
            terms.append((int(m[1]), "".join(sorted(m[2]))))
        return cls(field, tuple(sorted(terms, key=lambda t: t[1])))

    def encode(self):
        return " ".join(str(w)+f for w, f in self.terms)

    def score(self, view, unit=UNIT):
        """Unscaled sum in unit squared. Supports scalar and batched numeric views."""
        result = 0
        for w, f in self.terms:
            x = view[f[0]] if f else unit
            y = view[f[1]] if len(f) == 2 else unit
            result = result + w * x * y
        return result


@dataclass(frozen=True, slots=True)
class Rule:
    rank: Polynomial
    probe: Polynomial
    install: Polynomial
    restore: Polynomial
    update: Polynomial
    select: Polynomial

    def __post_init__(self):
        for name in FIELDS:
            obj = getattr(self, name)
            _check(type(obj) is Polynomial and obj.field == name)

    @classmethod
    def parse(cls, values) -> Rule:
        _check(type(values) is dict and set(values) == set(FIELDS))
        return cls(*(Polynomial.parse(name, values[name]) for name in FIELDS))

    def export(self):
        return {k: getattr(self, k).encode() for k in FIELDS}

    def credit(self, data):
        return scaled(self.update.score(data), 100 * UNIT * UNIT)


INITIAL = Rule.parse(START)


def _order(v):
    return (type(v) is tuple and len(v) == 12 and all(type(i) is int for i in v)
            and sorted(v) == list(range(1, 13)))


@lru_cache(maxsize=65_536)
def disagreement(keep: tuple, alternative: tuple):
    """Rank vectors are indexed by the shuffled candidate position. No truth index."""
    _check(_order(keep) and _order(alternative))
    first = keep.index(1)
    second = alternative.index(1)
    delta = 2 * DEN - RECIPROCAL[keep[second]] - RECIPROCAL[alternative[first]]
    disjoint = sum(x <= 3 < y for x, y in zip(keep, alternative, strict=True))
    distance = sum(abs(x-y) for x, y in zip(keep, alternative, strict=True))
    return (int(first != second)*UNIT, scaled(delta, 2*DEN),
            scaled(disjoint, 3), scaled(distance, 72))


def inspect_orders(orders):
    _check(type(orders) is tuple and len(orders) == 3 and _order(orders[0]))
    base, new, back = orders
    view = {}
    for alt, names, exists in ((new, "txhd", "i"), (back, "uvwz", "r")):
        metrics = (0,)*4 if alt is None else disagreement(base, alt)
        view.update(zip(names, metrics, strict=True))
        view[exists] = UNIT if alt is not None else 0
    view["c"] = UNIT if new and back and new.index(1) == back.index(1) else 0
    return view


def inspect_pool(rule, pool):
    """Read orderings only. Earlier shuffled positions resolve equal priorities."""
    _check(type(rule) is Rule and type(pool) is dict and 1 <= len(pool) <= 12)
    _check(all(type(i) is int and 0 <= i < 12 for i in pool))
    views = {idx: inspect_orders(row) for idx, row in pool.items()}
    chosen = max(views, key=lambda k: (rule.probe.score(views[k]), -k))
    rates = tuple(scaled(sum(v[k] for v in views.values()), len(views)*UNIT)
                  for k in ("t", "u"))
    return chosen, views[chosen], rates


def _triple(values, upper):
    _check(type(values) is tuple and len(values) == 3 and values[0] is not None)
    _check(all(x is None or (type(x) is int and 0 <= x <= upper) for x in values))


def before(turn, audit, prior, evidence, rates):
    """Visible evidence after choosing a single audit, before a decision."""
    _check(type(turn) is int and 1 <= turn <= 5)
    _triple(audit, DEN)
    _triple(prior, UNIT)
    _check(type(evidence) is dict and set(evidence) == set(PROBE))
    _check(type(rates) is tuple and len(rates) == 2)
    _check(all(type(v) is int and 0 <= v <= UNIT for v in (*evidence.values(), *rates)))
    _check(all(a is None or a in RECIPROCAL[1:] for a in audit))
    _check(all((a is None) == (b is None) for a, b in zip(audit, prior, strict=True)))
    result = {}
    for idx, keys, flag in ((1, "txhd", "i"), (2, "uvwz", "r")):
        _check(evidence[flag] == (0 if audit[idx] is None else UNIT))
        if audit[idx] is None:
            continue
        other = 3 - idx
        present = audit[other] is not None
        z = dict(zip("txhd", (evidence[k] for k in keys), strict=True))
        z.update(g=scaled(audit[idx]-audit[0], DEN), s=sign(audit[idx]-audit[0]),
                 b=scaled(audit[0], DEN), f=scaled(10*(prior[idx]-prior[0]), UNIT),
                 p=sign(prior[idx]-prior[0]), q=rates[idx-1],
                 r=(idx-1)*UNIT, c=int(present)*UNIT,
                 o=scaled(audit[other]-audit[0], DEN) if present else 0,
                 k=scaled(10*(prior[other]-prior[0]), UNIT) if present else 0,
                 a=turn*200)
        result[idx] = z
    return result


def memory_view(visible, state, i):
    _check(type(i) is int and i in (1, 2))
    _check(type(state) is tuple and len(state) == 2)
    _check(all(type(v) is int and -UNIT <= v <= UNIT for v in state))
    return dict(visible[i], m=state[i-1], n=state[2-i])


def choose(rule, visible, state):
    """Keep has score zero. A tie favors keep, then install, then restore."""
    scores = {0: 0}
    for i in visible:
        term = rule.install if i == 1 else rule.restore
        scores[i] = term.score(memory_view(visible, state, i))
    return max(scores, key=lambda i: (scores[i], -i))


def outcomes(utility, action, i):
    """A missed superior alternative and an enacted loss have opposite credit signs."""
    _check(type(utility) is tuple and len(utility) == 3)
    _check(type(action) is int and action in (0, 1, 2) and type(i) is int and i in (1, 2))
    _check(all(type(utility[j]) is int for j in (0, i, action)))
    chosen = action == i
    change = utility[i]-utility[0]
    advantage = utility[i] - utility[0 if chosen else action]
    error = -UNIT if chosen and change < 0 else UNIT if not chosen and advantage > 0 else 0
    return change, advantage, error


def after(visible, state, utility, action, total=DEN):
    """Only post-decision functions may see these five additional variables."""
    _check(type(total) is int and total > 0)
    _triple(utility, total)
    _check(set(visible) == {i for i in (1, 2) if utility[i] is not None})
    result = {}
    for i in visible:
        change, advantage, error = outcomes(utility, action, i)
        z = memory_view(visible, state, i)
        z.update(y=scaled(change, total), l=sign(change), e=error,
                 w=UNIT if action == i else 0, j=scaled(advantage, total))
        result[i] = z
    return result


def relearn(rule, past):
    """The current controller reinterprets old evidence under its own credit rule."""
    _check(type(rule) is Rule and len(past) <= 5)
    state = (0, 0)
    for visible, action, utility in past:
        z = after(visible, state, utility, action)
        state = tuple(rule.credit(z[i]) if i in z else state[i-1] for i in (1, 2))
    return state


def transition(stack, offer, action):
    """A restoration pops one installation. No implicit redo or silent replacement."""
    _check(type(stack) is tuple and stack and stack[0] == 0)
    _check(all(type(x) is int and 0 <= x <= 5 for x in stack))
    _check(tuple(sorted(set(stack))) == stack)
    _check(type(action) is int and action in (0, 1, 2))
    _check(offer is None or (type(offer) is int and stack[-1] < offer <= 5))
    if action == 1:
        _check(offer is not None)
        return (*stack, offer)
    if action == 2:
        _check(len(stack) >= 2)
        return stack[:-1]
    return stack
