"""Two-stage supervision of proposed changes on completed bibliographic tasks.

Only past generations enter the frozen state. Each group contributes one
observation per represented generation, regardless of delivery count.
"""
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction as Q

POLICIES = ("fixed", "joint", "entry", "continuation", "rotated", "last",
            "accept", "withdraw", "refuse")


def _four(items):
    if type(items) is not tuple or len(items) != 4:
        raise ValueError("Expected four simultaneous paths")


def _outcomes(previous, values):
    _four(values)
    for x, y in zip(previous, values, strict=True):
        if (x is None) != (y is None) or y is not None and type(y) is not Q:
            raise ValueError("Expected exact outcomes for the same delivered offers")


def _means(groups):
    return tuple((k, sum(v)/len(v)) for k, v in sorted(groups.items()))


@dataclass(frozen=True)
class _Batch:
    policy: str
    generation: int
    entry: tuple
    keep: tuple
    rotated_changes: int


def _predict(initial, values):
    return (initial+sum(values))/(len(values)+1)


def _decide(p, side, margin):
    if p == "accept":
        return True
    if p == "refuse":
        return False
    if p == "withdraw":
        return side == "entry"
    return margin > 0


@dataclass(frozen=True)
class State:
    policy: str
    history: tuple = ()

    def __post_init__(self):
        if self.policy not in POLICIES or type(self.history) is not tuple or any(
                type(item) is not _Batch or item.policy != self.policy or item.generation != g
                for g, item in enumerate(self.history, 1)):
            raise ValueError("Unknown supervisor or invalid history")

    def _evidence(self, side, key):
        if self.policy in ("fixed", "accept", "refuse", "withdraw"):
            return ()
        if (side, self.policy) in (("entry", "continuation"), ("keep", "entry")):
            return ()
        history = self.history[-1:] if self.policy == "last" else self.history
        return tuple(value for batch in history for k, value in getattr(batch, side) if k == key)

    def begin(self, signals):
        _four(signals)
        means, admit, used = [], [], []
        for signal in signals:
            if signal is None:
                means.append(None)
                admit.append(None)
                used.append(())
                continue
            if type(signal) is not tuple or len(signal) != 2 or any(type(a) is not Q for a in signal):
                raise ValueError("Expected a pair of exact signals")
            mean = sum(signal)/2
            values = self._evidence("entry", mean > 0)
            means.append(mean)
            admit.append(_decide(self.policy, "entry", _predict(mean, values)))
            used.append(values)
        return Entry(self, tuple(means), tuple(admit), tuple(used))


@dataclass(frozen=True)
class Entry:
    state: State
    means: tuple
    admit: tuple
    used: tuple

    def trial(self, values):
        _outcomes(self.means, values)
        forced, actions, used = [], [], []
        for mean, enter, b in zip(self.means, self.admit, values, strict=True):
            if b is None:
                forced.append(None)
                actions.append(None)
                used.append(())
                continue
            history = self.state._evidence("keep", (mean > 0, b > 0))
            score = _predict((2*mean+b)/3, history)
            keep = _decide(self.state.policy, "keep", score)
            forced.append(keep)
            actions.append("R" if not enter else "A" if keep else "W")
            used.append(history)
        return Trial(self, values, tuple(forced), tuple(actions), tuple(used))


@dataclass(frozen=True)
class Trial:
    entry: Entry
    values: tuple
    forced: tuple
    actions: tuple
    used: tuple

    def finish(self, terminal):
        _outcomes(self.values, terminal)
        state = self.entry.state
        groups = defaultdict(list)
        for i, m in enumerate(self.entry.means):
            if m is not None:
                groups[m > 0].append(i)
        entry, keep, changed = defaultdict(list), defaultdict(list), 0
        for key, paths in groups.items():
            for j, i in enumerate(paths):
                donor = paths[(j+1) % len(paths)] if state.policy == "rotated" else i
                c = terminal[donor]
                changed += int(c != terminal[i])
                b = self.values[i]
                entry[key].append((b + (c if self.forced[i] else 0))/2)
                keep[key, b > 0].append(c)
        batch = _Batch(state.policy, len(state.history)+1, _means(entry), _means(keep), changed)
        return State(state.policy, state.history+(batch,))
