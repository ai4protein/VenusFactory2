"""Controlled offline replays of review credit and the consequences of one choice.

These interventions apply to an already written schedule of proposals. They
cannot change the data, revise a proposal, or see any of the terminal outcomes.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

from . import audit_policy as p
from . import forecast_review as q
from . import forecast_trajectory as t

_REALIZED = frozenset("ylej")


def _check(ok):
    if not ok:
        raise ValueError("invalid review intervention")


def without_outcome_credit(rule: p.Rule) -> p.Rule:
    """Keep action and pre-choice inputs. In update alone set realized fields to zero."""
    _check(type(rule) is p.Rule)
    retained = tuple(pair for pair in rule.update.terms if _REALIZED.isdisjoint(pair[1]))
    return replace(rule, update=p.Polynomial("update", retained or ((0, ""),)))


@dataclass(frozen=True, slots=True)
class Consequence:
    """One available action at a factual decision, followed by ordinary review."""

    action: int
    subsequent: tuple[t.Step, ...]
    terminal: tuple[int, ...]

    def __post_init__(self):
        _check(type(self.action) is int and 0 <= self.action <= 2)
        _check(type(self.subsequent) is tuple and len(self.subsequent) <= 3)
        _check(all(type(x) is t.Step for x in self.subsequent))
        _check(type(self.terminal) is tuple and len(self.terminal) == 4)
        _check(all(type(x) is int and 10 <= x <= 990 for x in self.terminal))
        _check(not self.subsequent or self.subsequent[-1].predictions == self.terminal)


def _after(task, programs, estimates, stack, past, turn):
    steps = []
    for i in range(turn+1, 5):
        offer = i if programs[i] else None
        locations = q.positions(stack, offer)
        tracks = tuple(None if k is None else q.Track(estimates[k][:i], estimates[k][i: i+1 if i < 4 else 8])
                       for k in locations)
        menu = q.Menu(tracks, task.support[:i])
        controller = programs[stack[-1]]
        state = q.remember(controller, past)
        action = p.choose(controller, menu.evidence(), state)
        result = t.Step(locations, stack[-1], state, menu, action)
        steps.append(result)
        stack = p.transition(stack, offer, action)
        _check(stack[-1] == result.version)
        if i < 4:
            past += (result.grade(task.support[i:i+1]),)
    return tuple(steps)


def consequences(task: t.Task, programs: tuple[p.Rule | None, ...]):
    """Compare all branches at each factual prefix of a five-version active trajectory.

    Return the original four choices and four tuples of outcomes indexed by
    action, including None when a proposal or previous version is absent.
    Later policies reinterpret the intervention itself in their own memory.
    """
    path = t.sequence(task, programs)
    estimates = tuple(None if r is None else task.forecasts(r) for r in programs)
    stack, past = (0,), ()
    comparisons = []
    for turn, step in enumerate(path, 1):
        offer = step.positions[1]
        _check(q.positions(stack, offer) == step.positions)
        branches = []
        for action, candidate in enumerate(step.positions):
            if candidate is None:
                branches.append(None)
                continue
            next_stack = p.transition(stack, offer, action)
            _check(next_stack[-1] == candidate)
            if turn == 4:
                item = Consequence(action, (), step.menu.tracks[action].new)
            else:
                record = q.Review(step.menu, action, task.support[turn:turn+1])
                remaining = _after(task, programs, estimates, next_stack, past+(record,), turn)
                item = Consequence(action, remaining, remaining[-1].predictions)
            if action == step.choice:
                _check(item.subsequent == path[turn:] and item.terminal == path[-1].predictions)
            branches.append(item)
        comparisons.append(tuple(branches))
        stack = p.transition(stack, offer, step.choice)
        if turn < 4:
            past += (step.grade(task.support[turn:turn+1]),)
    return path, tuple(comparisons)
