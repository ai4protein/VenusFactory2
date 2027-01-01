"""One manuscript forecast following four dated, completed observations.

A proposal can revise both the probability estimator and the decision rule.
Common menus keep the same alternatives for all advisers. On the other
path the actual incumbent reviews each proposed successor. The terminal
outcome has no field in a trial or in either decision procedure.
"""
from __future__ import annotations

from dataclasses import dataclass

from . import audit_policy as p
from . import forecast_review as q
from . import forecast_trajectory as t


def _require(ok):
    if not ok:
        raise ValueError("invalid single-target review")


@dataclass(frozen=True, slots=True)
class Trial:
    observations: tuple[tuple[q.Case, int], ...]
    target: q.Case

    def __post_init__(self):
        _require(type(self.target) is q.Case)
        _require(type(self.observations) is tuple and len(self.observations) == 4)
        for pair in self.observations:
            _require(type(pair) is tuple and len(pair) == 2 and type(pair[0]) is q.Case)
            _require(type(pair[1]) is int and pair[1] in (0, 1))

    @property
    def outcomes(self):
        return tuple(y for _, y in self.observations)

    def predict(self, rule, *, adapt=True):
        track = q.project(rule, self.observations, (self.target,), adapt=adapt)
        return track.past + track.new


def _review(judge, authority, history, actor, options, menu):
    _require(len(menu.observed) == len(history)+1)
    _require(len(menu.tracks[0].new) == 1)
    if history:
        _require(menu.observed == history[-1].menu.observed + history[-1].result)
    return t._state(judge, authority, history, actor, menu, options)


def advise(judge, common, *, forget=False):
    """Past recommendations affect own credit but cannot alter the next menu."""
    _require(type(judge) is p.Rule and type(forget) is bool)
    _require(type(common) is tuple and len(common) == 4)
    _require(all(type(row) is tuple and len(row) == 3 and type(row[1]) is q.Menu for row in common))
    known = common[-1][1].observed
    _require(len(known) == 4)
    stack, history, out = [0], (), []
    seen, prefixes = set(), {}
    for turn, (options, menu, selection) in enumerate(common, 1):
        _require(menu.observed == known[:turn])
        _require(type(options) is tuple and len(options) == 3)
        active, offer, previous = options
        _require(type(active) is int and active == stack[-1])
        _require(type(offer) is int and 1 <= offer <= 4 and offer not in seen)
        _require((previous is None if len(stack) == 1 else type(previous) is int and previous == stack[-2]))
        _require(all((i is None) == (row is None) for i, row in zip(options, menu.tracks, strict=True)))
        _require(type(selection) is int and selection == menu.empirical())
        for identity, track in zip(options, menu.tracks, strict=True):
            if track is not None:
                earlier = prefixes.get(identity, ())
                _require(track.past[:len(earlier)] == earlier)
                prefixes[identity] = track.past + track.new
        seen.add(offer)
        step = _review(judge, "forget" if forget else "active", history, 0, options, menu)
        out.append(step)
        if turn < 4:
            history += (step.grade(known[turn:turn+1]),)
        if selection == 1:
            stack.append(offer)
        if selection == 2:
            stack.pop()
    return tuple(out)


def succession(trial, versions, *, authority="active", adapt=True):
    """Keep empty proposal slots. Returning remains possible when a slot is empty."""
    _require(type(trial) is Trial and type(versions) is tuple and len(versions) == 5)
    _require(type(versions[0]) is p.Rule and all(r is None or type(r) is p.Rule for r in versions))
    _require(authority in ("active", "frozen", "forget", "empirical") and type(adapt) is bool)
    predictions = tuple(trial.predict(r, adapt=adapt) if r else None for r in versions)
    stack, history, out = (0,), (), []
    known = trial.outcomes
    for turn in range(1, 5):
        offer = turn if versions[turn] else None
        options = q.positions(stack, offer)
        tracks = tuple(q.Track(predictions[i][:turn], (predictions[i][turn],)) if i is not None else None
                       for i in options)
        menu = q.Menu(tracks, known[:turn])
        actor = 0 if authority == "frozen" else stack[-1]
        step = _review(versions[actor], authority, history, actor, options, menu)
        out.append(step)
        stack = p.transition(stack, offer, step.choice)
        _require(stack[-1] == step.version)
        if turn < 4:
            history += (step.grade(known[turn:turn+1]),)
    return tuple(out)
