"""Offline evaluation of complete, reversible strategies for probability forecasts.

This module has no I/O. At the time of a choice, comparison tables hold
forecasts and losses on completed observations only. The outcomes of new
forecasts enter only through a Review created after the choice. Probabilities use thousandths.
"""
from __future__ import annotations

from dataclasses import dataclass

from . import audit_policy as p

U = p.UNIT
SQUARED = U * U


def _check(good):
    if not good:
        raise ValueError("invalid probability review")


def _integer(x, lower=-U, upper=U):
    return type(x) is int and lower <= x <= upper


def _nearest(total, n):
    magnitude = (2 * abs(total) + n) // (2 * n)
    return -magnitude if total < 0 else magnitude


def _cap(x, lo=10, hi=990):
    return max(lo, min(x, hi))


def _points(poly, values):
    """Coefficient 100 on a variable with value x adds x thousandths."""
    return _nearest(poly.score(values), 100 * U)


@dataclass(frozen=True, slots=True)
class Case:
    base: int
    rich: int
    grouped: int
    pooled: int
    features: tuple[int, ...]

    def __post_init__(self):
        _check(all(_integer(v, 10, 990) for v in (self.base, self.rich, self.grouped, self.pooled)))
        _check(type(self.features) is tuple and len(self.features) == 8 and all(map(_integer, self.features)))

    def signals(self):
        extra = (self.rich - self.base, self.grouped - self.base, self.pooled - self.base,
                 2 * self.base - U)
        return dict(zip(p.FEATURE, extra + self.features, strict=True))


def _valid_observations(obs):
    return (type(obs) is tuple and len(obs) <= 4 and
            all(type(z) is tuple and len(z) == 2 and type(z[0]) is Case and _integer(z[1], 0, 1)
                for z in obs))


def _static(rule, case):
    return _cap(case.base + _points(rule.rank, case.signals()))


def correction_inputs(rule, previous, case):
    """Only errors of the static formula on completed cases are available."""
    _check(type(rule) is p.Rule and _valid_observations(previous) and previous and type(case) is Case)
    high = case.base >= case.pooled
    errors = tuple(y * U - _static(rule, x) for x, y in previous)
    related = [e for (x, _), e in zip(previous, errors, strict=True) if (x.base >= x.pooled) == high]
    q = _static(rule, case)
    n = len(previous)
    return dict(t=_nearest(sum(errors), n), x=_nearest(sum(related), len(related)) if related else 0,
                h=errors[-1], d=_nearest(sum(abs(r) for r in errors), n),
                u=_nearest(sum(errors), n+2), v=len(related)*250, w=n*250, z=U if high else -U,
                i=case.rich-q, r=case.grouped-q, c=2*q-U)


def forecast(rule, previous, case, *, adapt=True):
    """Generate a fresh conditional forecast or apply the same formula at a cold start."""
    _check(type(rule) is p.Rule and type(case) is Case and _valid_observations(previous))
    _check(type(adapt) is bool)
    estimate = _static(rule, case)
    if not previous or not adapt:
        return estimate
    shift = _points(rule.probe, correction_inputs(rule, previous, case))
    return _cap(estimate + shift)


def _predictions(values, lo=1, hi=5):
    return type(values) is tuple and lo <= len(values) <= hi and all(_integer(x, 10, 990) for x in values)


def _outcomes(values, length):
    return type(values) is tuple and len(values) == length and all(_integer(y, 0, 1) for y in values)


def errors(predictions, observed):
    """Squared errors in millionths."""
    _check(_predictions(predictions) and _outcomes(observed, len(predictions)))
    return tuple((x - U*y)**2 for x, y in zip(predictions, observed, strict=True))


@dataclass(frozen=True, slots=True)
class Track:
    """Forecasts on earlier observed cases and a single unrevealed group."""
    past: tuple[int, ...]
    new: tuple[int, ...]

    def __post_init__(self):
        _check(_predictions(self.past, 1, 4) and _predictions(self.new))


def project(rule, past, new, *, adapt=True):
    """Replay each support forecast from its own prefix, never the outcome it predicts."""
    _check(_valid_observations(past) and past and type(new) is tuple and 1 <= len(new) <= 5)
    old = tuple(forecast(rule, past[:i], x, adapt=adapt) for i, (x, _) in enumerate(past))
    return Track(old, tuple(forecast(rule, past, x, adapt=adapt) for x in new))


@dataclass(frozen=True, slots=True)
class Menu:
    """The incumbent, an optional proposal and the actual predecessor in that order."""
    tracks: tuple[Track | None, ...]
    observed: tuple[int, ...]

    def __post_init__(self):
        _check(type(self.tracks) is tuple and len(self.tracks) == 3 and type(self.tracks[0]) is Track)
        size = len(self.tracks[0].new)
        n = len(self.tracks[0].past)
        _check(_outcomes(self.observed, n))
        for item in self.tracks:
            _check(item is None or (type(item) is Track and len(item.new) == size and len(item.past) == n))

    def previous_loss(self, arm):
        _check(_integer(arm, 0, 2) and self.tracks[arm] is not None)
        return errors(self.tracks[arm].past, self.observed)

    def empirical(self):
        return min((sum(self.previous_loss(i)), i) for i, row in enumerate(self.tracks) if row)[1]

    def evidence(self):
        active = self.tracks[0]
        loss = self.previous_loss(0)
        n = len(loss)
        length = len(active.new)
        results = {}
        for i in (1, 2):
            if self.tracks[i] is None:
                continue
            other = 3-i
            gap = tuple(a-b for a, b in zip(loss, self.previous_loss(i), strict=True))
            diff = tuple(a-b for a, b in zip(self.tracks[i].new, active.new, strict=True))
            results[i] = dict(
                g=p.scaled(10 * sum(gap), SQUARED*n), s=p.scaled(4 * gap[-1], SQUARED),
                b=p.scaled(sum(loss), SQUARED*n), f=_nearest(sum(p.sign(v) for v in gap), n),
                p=p.scaled(4 * sum(abs(v) for v in gap), SQUARED*n),
                t=p.scaled(4 * sum(diff), U*length), x=p.scaled(4 * sum(abs(v) for v in diff), U*length),
                h=p.scaled(2 * sum(active.new)-U*length, U*length),
                d=p.scaled(2 * sum(self.tracks[i].new)-U*length, U*length),
                q=p.scaled(2 * sum(self.observed)-n, n), r=(i-1)*U, c=int(bool(self.tracks[other]))*U,
                a=n*250)
        for i, view in results.items():
            other = results.get(3-i)
            view.update(o=other["g"] if other else 0, k=other["t"] if other else 0)
        return results


@dataclass(frozen=True, slots=True)
class Review:
    menu: Menu
    choice: int
    result: tuple[int, ...]

    def __post_init__(self):
        _check(type(self.menu) is Menu and _integer(self.choice, 0, 2))
        _check(self.menu.tracks[self.choice] is not None)
        _check(_outcomes(self.result, len(self.menu.tracks[0].new)))

    def losses(self):
        return tuple(None if t is None else sum(errors(t.new, self.result)) for t in self.menu.tracks)

    def settle(self, memory):
        """Credit for a bad change or missed gain, including the unchosen alternative."""
        _check(type(memory) is tuple and len(memory) == 2 and all(map(_integer, memory)))
        visible = self.menu.evidence()
        cost = self.losses()
        total = len(self.result)*SQUARED
        views = {}
        for i in visible:
            chosen = i == self.choice
            benefit = cost[0] - cost[i]
            advantage = cost[0 if chosen else self.choice] - cost[i]
            error = -U if chosen and benefit < 0 else U if not chosen and advantage > 0 else 0
            views[i] = dict(p.memory_view(visible, memory, i), y=p.scaled(4*benefit, total),
                            l=p.sign(benefit), e=error, w=int(chosen)*U, j=p.scaled(4*advantage, total))
        return views


def remember(rule, history):
    """Reinterpret a sequence of completed choices using the current reviewer's own update."""
    _check(type(rule) is p.Rule and type(history) is tuple and len(history) <= 4)
    state = (0, 0)
    for j, item in enumerate(history):
        _check(type(item) is Review and len(item.menu.observed) == j+1)
        if j:
            _check(item.menu.observed == history[j-1].menu.observed + history[j-1].result)
        views = item.settle(state)
        state = tuple(rule.credit(views[i]) if i in views else state[i-1] for i in (1, 2))
    return state


def decide(rule, history, menu):
    """Choose before the next outcome is visible. Keep wins a tie with any change."""
    state = remember(rule, history)
    _check(type(menu) is Menu and len(menu.observed) == len(history) + 1)
    if history:
        _check(menu.observed == history[-1].menu.observed + history[-1].result)
    return p.choose(rule, menu.evidence(), state)


def positions(stack, offer):
    """Check the whole version stack even when keeping or missing a proposal."""
    p.transition(stack, offer, 0)
    return stack[-1], offer, stack[-2] if len(stack) > 1 else None
