"""Compare numerical reviewers on the same completed bibliographic examples.

Construct a replay before attaching outcomes. Each column represents one
effective draft. A single immutable menu per example prevents comparisons
between different sets of final options. Nothing here promotes a draft.
"""
from __future__ import annotations

from dataclasses import dataclass

from . import audit_policy as p
from . import dated_review as d
from . import forecast_review as q


def _require(test):
    if not test:
        raise ValueError("invalid matched forecast history")


def _probability(value):
    return type(value) is int and 10 <= value <= 990


def _mean(total, n):
    value = (2 * abs(total) + n) // (2 * n)
    return -value if total < 0 else value


@dataclass(frozen=True, slots=True)
class Draft:
    cold: int
    adapted: int
    choose: int
    without_credit: int

    def __post_init__(self):
        _require(_probability(self.cold) and _probability(self.adapted))
        _require(all(type(i) is int and i in (0, 1, 2) for i in (self.choose, self.without_credit)))


@dataclass(frozen=True, slots=True)
class Replay:
    options: tuple[int, int, int | None]
    drafts: tuple[Draft, ...]

    def __post_init__(self):
        _require(type(self.options) is tuple and len(self.options) == 3)
        _require(_probability(self.options[0]) and _probability(self.options[1]))
        _require(self.options[2] is None or _probability(self.options[2]))
        _require(type(self.drafts) is tuple and self.drafts)
        for item in self.drafts:
            _require(type(item) is Draft)
            _require(self.options[item.choose] is not None and self.options[item.without_credit] is not None)

    def export(self):
        return [self.options, [[s.cold, s.adapted, s.choose, s.without_credit] for s in self.drafts]]


def replay(trial: d.Trial, history: tuple, drafts: tuple[p.Rule, ...]) -> Replay:
    """Replay each draft from empty memory on one shared schedule of proposals."""
    _require(type(trial) is d.Trial and type(history) is tuple and len(history) == 4)
    _require(type(drafts) is tuple and drafts and all(type(r) is p.Rule for r in drafts))
    outcomes = []
    for rule in drafts:
        full = d.advise(rule, history)[-1]
        _require(full.menu.observed == trial.outcomes)
        muted = d.advise(rule, history, forget=True)[-1]
        outcomes.append(Draft(q.forecast(rule, (), trial.target),
                              q.forecast(rule, trial.observations, trial.target),
                              full.choice, muted.choice))
    options = tuple(row.new[0] if row else None for row in history[-1][1].tracks)
    return Replay(options, tuple(outcomes))


def _effects(cost, action):
    """Excess cost for a bad install, missed install, bad return and missed return."""
    bad = []
    for i in (1, 2):
        gain = cost[0] - cost[i] if cost[i] is not None else 0
        bad.extend((-gain if action == i and gain <= -1000 else 0,
                    gain if action == 0 and gain >= 1000 else 0))
    return tuple(bad)


def _grade(cost, outcome, draft):
    residual = 1000 * outcome - draft.cold
    move = draft.adapted - draft.cold
    cold = residual ** 2
    adapted = (residual - move) ** 2
    projection = 2 * move * residual
    penalty = move ** 2
    _require(cold - adapted == projection - penalty)
    chosen = cost[draft.choose]
    without = cost[draft.without_credit]
    regret = chosen - min(x for x in cost if x is not None)
    return (cold, adapted, cold - adapted, projection, penalty, chosen, without, regret)


def _change(before, after, costs):
    """Track errors removed and introduced separately, even when counts cancel."""
    groups = [[0, 0, 0] for _ in range(4)]
    transitions = [[0, 0] for _ in range(9)]
    original = updated = 0
    for a, b, loss in zip(before, after, costs, strict=True):
        original += loss[a.choose]
        updated += loss[b.choose]
        cell = transitions[3*a.choose + b.choose]
        cell[0] += 1
        cell[1] += loss[a.choose] - loss[b.choose]
        for row, x, y in zip(groups, _effects(loss, a.choose), _effects(loss, b.choose), strict=True):
            row[0] += int(x > 0 and not y)
            row[1] += int(y > 0 and not x)
            row[2] += x - y
    n = len(costs)
    _require(sum(x[0] for x in transitions) == n)
    _require(sum(x[1] for x in transitions) == original - updated)
    for row in (*transitions, *groups):
        row[-1] = _mean(row[-1], n)
    return dict(errors=groups, moves=transitions)


def summarize(rows: tuple[Replay, ...], outcomes: tuple[int, ...]) -> dict:
    """Attach completed labels once per row. Means use the full cohort and millionths."""
    _require(type(rows) is tuple and rows and all(type(r) is Replay for r in rows))
    _require(type(outcomes) is tuple and len(outcomes) == len(rows))
    _require(all(type(y) is int and y in (0, 1) for y in outcomes))
    _require(all(len(r.drafts) == len(rows[0].drafts) for r in rows))
    costs = [tuple((v - 1000*y)**2 if v is not None else None for v in r.options)
             for r, y in zip(rows, outcomes, strict=True)]
    columns = list(zip(*(r.drafts for r in rows), strict=True))
    grades = []
    for version in columns:
        vectors = [_grade(cost, flag, item)
                   for cost, flag, item in zip(costs, outcomes, version, strict=True)]
        grades.append([_mean(sum(v), len(rows)) for v in zip(*vectors, strict=True)])
    return dict(scores=grades,
                first=_change(columns[0], columns[-1], costs),
                previous=_change(columns[max(0, len(columns)-2)], columns[-1], costs))
