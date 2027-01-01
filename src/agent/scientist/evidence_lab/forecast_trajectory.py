"""Replay a sequence of whole forecasting and reviewing strategies on a fresh task."""
from __future__ import annotations

from dataclasses import dataclass

from . import audit_policy as p
from . import forecast_review as q


def _check(ok):
    if not ok:
        raise ValueError("invalid forecast sequence")


@dataclass(frozen=True, slots=True)
class Task:
    articles: tuple[q.Case, ...]
    support: tuple[int, ...]

    def __post_init__(self):
        _check(type(self.articles) is tuple and len(self.articles) == 8)
        _check(all(type(x) is q.Case for x in self.articles))
        _check(type(self.support) is tuple and len(self.support) == 4)
        _check(all(type(y) is int and y in (0, 1) for y in self.support))

    def forecasts(self, rule, *, adapt=True):
        """Four prefix-only estimates and four fresh estimates after reveal of the fourth flag."""
        history = tuple(zip(self.articles[:4], self.support, strict=True))
        track = q.project(rule, history, self.articles[4:], adapt=adapt)
        return track.past+track.new


@dataclass(frozen=True, slots=True)
class Step:
    positions: tuple[int | None, ...]
    actor: int | None
    memory: tuple[int, int]
    menu: q.Menu
    choice: int

    @property
    def version(self):
        return self.positions[self.choice]

    @property
    def predictions(self):
        return self.menu.tracks[self.choice].new

    def grade(self, labels):
        return q.Review(self.menu, self.choice, labels)

    def export(self):
        """A compact record of available options, not just the chosen probability."""
        return [self.positions, self.actor, self.memory, self.choice,
                [t.new if t is not None else None for t in self.menu.tracks]]


def _state(policy, decision, past, role, menu, options):
    """A frozen authority can review without changing its own credit rule."""
    if decision == "empirical":
        return Step(options, None, (0, 0), menu, menu.empirical())
    _check(type(policy) is p.Rule)
    memory = q.remember(policy, past) if decision != "forget" else (0, 0)
    chosen = p.choose(policy, menu.evidence(), memory)
    return Step(options, role, memory, menu, chosen)


def sequence(task, versions, *, authority="active", adapt=True):
    """An installation changes the reviewer as well as the numerical forecaster.

    Each slot corresponds to a proposed version, including missing versions.
    A failed proposal never creates a second copy of the incumbent.
    """
    _check(type(task) is Task and type(versions) is tuple and len(versions) == 5)
    _check(type(versions[0]) is p.Rule and all(t is None or type(t) is p.Rule for t in versions))
    _check(authority in ("active", "frozen", "empirical", "forget"))
    predictions = tuple(task.forecasts(v, adapt=adapt) if v else None for v in versions)
    stack, past = (0,), ()
    trajectory = []
    for turn in range(1, 5):
        new = turn if versions[turn] else None
        available = q.positions(stack, new)
        end = turn+1 if turn < 4 else 8
        tracks = tuple(q.Track(predictions[i][:turn], predictions[i][turn:end]) if i is not None else None
                       for i in available)
        menu = q.Menu(tracks, task.support[:turn])
        actor = 0 if authority == "frozen" else stack[-1]
        item = _state(versions[actor], authority, past, actor, menu, available)
        trajectory.append(item)
        stack = p.transition(stack, new, item.choice)
        _check(stack[-1] == item.version)
        if turn < 4:
            past += (item.grade(task.support[turn:turn+1]),)
    return tuple(trajectory)


def advice(rule, common, *, forget=False):
    """Grade a reviewer on externally supplied menus without altering the common path."""
    _check(type(rule) is p.Rule and type(common) is tuple and len(common) == 4)
    _check(type(forget) is bool)
    history, result = (), []
    known = common[-1][1].observed
    _check(len(known) == 4)
    for t, (positions, menu, _) in enumerate(common, 1):
        _check(type(menu) is q.Menu and menu.observed == known[:t])
        _check(type(positions) is tuple and len(positions) == 3)
        _check(all((i is None) == (v is None) for i, v in zip(positions, menu.tracks, strict=True)))
        _check(len(menu.tracks[0].new) == (1 if t < 4 else 4))
        step = _state(rule, "forget" if forget else "active", history, 0, menu, positions)
        result.append(step)
        if t < 4:
            history += (step.grade(known[t:t+1]),)
    return tuple(result)
