"""Learn how to revise a bibliographic approval policy on completed audits only.

A decision can be made with twelve labels. Four additional outcomes
are required to close the audit. Neither the ranking features nor a
fitted policy has an interface for unobserved outcomes. Offline use only.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction as Q
import json
from math import fsum, isfinite, sqrt

from .offline_replay import _data, _evaluate, _literal, _unique
from .return_policy import _expression


MILLION = 1_000_000
PARENTS = ("average", "recent", "discount")
_FIELDS = "b c d h w j r p"
_ALLOWED = {"credit": _FIELDS + " g a f i u v", "score": _FIELDS + " t m"}


def _check(ok):
    if not ok:
        raise ValueError("Invalid journal decision input")


def _vector(values, length, upper):
    _check(type(values) in (tuple, list) and len(values) == length)
    _check(all(type(x) is int and 0 <= x <= upper for x in values))


def _unit(v):
    return max(Q(0), min(Q(1), v))


def _mse(values, truth):
    return sum((p - y) ** 2 for p, y in zip(values, truth, strict=True)) / len(values)


def _features(active, other, review, word, displaced, restore):
    def advantage(a, b):
        return float(_mse(active[a:b], review[a:b]) - _mse(other[a:b], review[a:b]))
    change = tuple(x - y for x, y in zip(other[12:], active[12:], strict=True))
    return (advantage(4, 8), advantage(8, 12), float(sum(x*x for x in change) / 4),
            float(sum(change) / 4), float(word), float(displaced), float(restore))


@dataclass(frozen=True, slots=True)
class Option:
    action: str
    features: tuple[float, ...]

    def __post_init__(self):
        _check(self.action in ("install", "restore"))
        _check(type(self.features) is tuple and len(self.features) == 7)
        _check(all(type(v) is float and -1 <= v <= 1 for v in self.features))
        _check(self.features[2] >= 0 and all(v in (0, 1) for v in self.features[4:]))
        _check(self.features[-1] == int(self.action == "restore"))

    def vector(self):
        b, c, d, h, w, j, r = self.features
        return (1.0, 4*b, 4*c, 8*d, 2*h, w, j, r)

    def prior(self, parent):
        b, c, d = self.features[:3]
        _check(parent in PARENTS)
        return {"average": (b+c)/2, "recent": c, "discount": (b+3*c-d)/4}[parent]

    def fields(self, parent):
        return dict(zip(_FIELDS.split(), (*self.features, self.prior(parent)), strict=True))


@dataclass(frozen=True, slots=True)
class Screen:
    current: str
    displaced: str | None
    options: tuple[Option, ...]
    predictions: tuple[tuple[Q, ...], ...]

    def __post_init__(self):
        _check(self.current in ("word", "local"))
        _check(self.displaced is None or {self.current, self.displaced} == {"word", "local"})
        names = ("install", "restore") if self.displaced else ("install",)
        _check(type(self.options) is tuple and all(type(o) is Option for o in self.options))
        _check(tuple(o.action for o in self.options) == names)
        _check(all(o.features[4:6] == (float(self.current == "word"), float(bool(self.displaced)))
                   for o in self.options))
        _check(type(self.predictions) is tuple and len(self.predictions) == len(names)+1)
        for seq in self.predictions:
            _check(type(seq) is tuple and len(seq) == 4)
            _check(all(type(p) is Q and 0 <= p <= 1 for p in seq))

    def pick(self, scores):
        """The zero-score incumbent wins ties, then the new offer."""
        _check(len(scores) == len(self.options))
        _check(all(type(x) in (float, int) and isfinite(x) for x in scores))
        values = (0.0, *scores)
        return ("keep", "install", "restore")[values.index(max(values))]

    def parent_choice(self, parent):
        return self.pick([o.prior(parent) for o in self.options])

    def close(self, outcomes):
        _vector(outcomes, 4, 1)
        return Audit(self, tuple(_mse(seq, outcomes) for seq in self.predictions))


def open_screen(probabilities, review, prevalence, initial):
    """Accept 16 forecasts in millionths, only the first 12 binary labels."""
    _vector(probabilities, 16, MILLION)
    _vector(review, 12, 1)
    _vector([prevalence], 1, MILLION)
    _check(initial in ("word", "local"))
    word = tuple(Q(p, MILLION) for p in probabilities)
    local = ((sum(review[:4]) + 2*Q(prevalence, MILLION))/6,) * 16
    residual = (sum(review[:4]) - sum(word[:4])) / 6
    offer = tuple(_unit(p + residual) for p in word)
    models = {"word": word, "local": local}
    other = "word" if initial == "local" else "local"

    def early(name):
        return _mse(models[name][4:8], review[4:8])

    active = other if early(other) < early(initial) else initial
    previous = initial if active != initial else None
    entries = [("install", offer)]
    if previous:
        entries.append(("restore", models[previous]))
    options = tuple(Option(name, _features(models[active], predictions, review, active == "word",
                                           previous is not None, name == "restore"))
                    for name, predictions in entries)
    terminal = (models[active][12:], *(pred[12:] for _, pred in entries))
    return Screen(active, previous, options, terminal)


@dataclass(frozen=True, slots=True)
class Audit:
    screen: Screen
    losses: tuple[Q, ...]

    def __post_init__(self):
        _check(type(self.screen) is Screen and type(self.losses) is tuple)
        _check(len(self.losses) == 1 + len(self.screen.options))
        _check(all(type(v) is Q and 0 <= v <= 1 for v in self.losses))

    def losses_by_action(self):
        return dict(zip(("keep", *(o.action for o in self.screen.options)), self.losses, strict=True))

    def errors(self, action):
        values = self.losses_by_action()
        _check(action in values)
        selected, best, keep = values[action], min(self.losses), self.losses[0]
        return (float(keep - best) if action == "keep" else 0.0,
                float(max(Q(), selected - keep)) if action == "install" else 0.0,
                float(max(Q(), selected - keep)) if action == "restore" else 0.0,
                float(selected - best))

    def teaching(self, parent):
        action = self.screen.parent_choice(parent)
        f, i, u, v = self.errors(action)
        for o, loss in zip(self.screen.options, self.losses[1:], strict=True):
            yield o, dict(o.fields(parent), g=float(self.losses[0] - loss), a=float(o.action == action),
                          f=f, i=i, u=u, v=v)


def _ridge(samples):
    """Penalized normal equations solved by Cholesky factorization."""
    n = 8
    lower = [[0.0]*n for _ in range(n)]
    rhs = []
    for i in range(n):
        rhs.append(fsum(w*x[i]*y for x, y, w in samples))
        for j in range(i+1):
            v = fsum(w*x[i]*x[j] for x, _, w in samples)
            v -= fsum(lower[i][k]*lower[j][k] for k in range(j))
            if i == j:
                lower[i][i] = sqrt(v + (2.0 if i else 0.5))
            else:
                lower[i][j] = v / lower[j][j]
    for i in range(n):
        rhs[i] = (rhs[i] - fsum(lower[i][k]*rhs[k] for k in range(i))) / lower[i][i]
    for i in reversed(range(n)):
        rhs[i] = (rhs[i] - fsum(lower[k][i]*rhs[k] for k in range(i+1, n))) / lower[i][i]
    return tuple(rhs)


def _apply(expr, fields):
    values = {k: Q(round(v*MILLION), MILLION) for k, v in fields.items()}
    out = max(-1, min(1, _evaluate(expr, values)))
    return round(out * MILLION) / MILLION


@dataclass(frozen=True, slots=True, init=False)
class Updater:
    """The credit expression fits the policy. Only score is used at decision time."""
    credit: tuple | Q | str
    score: tuple | Q | str

    def __init__(self, obj):
        _check(type(obj) is dict and obj.keys() == _ALLOWED.keys())
        for key, names in _ALLOWED.items():
            object.__setattr__(self, key, _expression(obj[key], frozenset(names.split()))[0])

    def export(self):
        return dict(credit=_data(self.credit), score=_data(self.score))

    @classmethod
    def decode(cls, fields):
        parsed = {}
        for k, names in _ALLOWED.items():
            _check(type(fields.get(k)) is str and 0 < len(fields[k]) <= 2400)
            value = fields[k].strip()
            parsed[k] = value if value in names.split() else json.loads(
                value, object_pairs_hook=_unique, parse_int=_literal,
                parse_float=_literal, parse_constant=_literal)
        return cls(parsed)

    def examples(self, parent, history):
        _check(parent in PARENTS and type(history) in (tuple, list))
        for entry in history:
            _check(type(entry) is Audit)
            for option, fields in entry.teaching(parent):
                yield option.vector(), _apply(self.credit, fields), 1.0 / len(entry.screen.options)

    def fit(self, parent, history):
        samples = list(self.examples(parent, history))
        means = []
        for restore in (0, 1):
            credits = [y for x, y, _ in samples if x[7] == restore]
            means.append(fsum(credits)/len(credits) if credits else 0.0)
        return Approval(parent, self.score, _ridge(samples), tuple(means))


@dataclass(frozen=True, slots=True)
class Approval:
    parent: str
    expression: tuple | Q | str
    coefficients: tuple[float, ...]
    means: tuple[float, ...]

    def scores(self, screen):
        _check(type(screen) is Screen)
        values = []
        for option in screen.options:
            pred = fsum(a*b for a, b in zip(self.coefficients, option.vector(), strict=True))
            fields = dict(option.fields(self.parent), t=pred, m=self.means[int(option.action == "restore")])
            values.append(_apply(self.expression, fields))
        return values

    def choose(self, screen):
        _check(type(screen) is Screen)
        return screen.pick(self.scores(screen))


START = Updater({"credit": ["sub", "g", "p"], "score": ["add", "p", ["mul", 0.5, "t"]]})
RIDGE = Updater({"credit": "g", "score": "t"})
