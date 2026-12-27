"""Offline corrections to one vote from earlier, completed comparisons.

The logged rule supplies the vote at each prefix. After a disagreement it
resumes control for the rest of the comparison. Training always reconstructs
the original review, including its shadow votes after stopping. These votes
are required for measurement but never exposed in the prefix interface.
"""
from __future__ import annotations

from dataclasses import dataclass

METHODS = ("continuation", "hindsight", "stage_continuation", "stage_hindsight", "rotated")


def _window(values, slots, size):
    if type(slots) is not int or not 1 <= slots <= 10**9:
        raise ValueError("Invalid per-window budget")
    if type(values) is not tuple or len(values) not in size or any(
        type(n) is not int or abs(n) > slots for n in values
    ):
        raise ValueError("Expected one integer difference per visible window")


def _signs(values):
    return tuple((x > 0) - (x < 0) for x in values)


def _length(votes):
    return (votes + (False,)).index(False)


@dataclass(frozen=True, slots=True)
class Episode:
    """A complete matched case in integer hits, including all three votes."""

    number: int
    slots: int
    differences: tuple[int, int, int, int]
    votes: tuple[bool, bool, bool]

    def __post_init__(self):
        if type(self.number) is not int or self.number < 1:
            raise ValueError("Episode numbering starts at one")
        _window(self.differences, self.slots, (4,))
        if type(self.votes) is not tuple or len(self.votes) != 3 or any(
            type(v) is not bool for v in self.votes
        ):
            raise ValueError("Need the original votes, including shadow votes")

    @property
    def used(self):
        """Number of windows using the proposed method after initial evidence."""
        return _length(self.votes)

    @property
    def reached(self):
        return min(3, self.used + 1)

    @property
    def realized(self):
        return sum(self.differences[1:1 + self.used])

    @property
    def continuation(self):
        _, b, c, d = self.differences
        install = c + self.votes[2] * d
        return b + self.votes[1] * install, install, d

    @property
    def hindsight(self):
        _, b, c, d = self.differences
        install = c + max(0, d)
        return b + max(0, install), install, d

    def flip(self, stage):
        """Zero-based reached vote. Return the modified window count and gain."""
        if type(stage) is not int or not 0 <= stage < self.reached:
            raise ValueError("Cannot change an unreached vote")
        votes = list(self.votes)
        votes[stage] = not votes[stage]
        used = _length(tuple(votes))
        gain = sum(self.differences[1:1 + used]) - self.realized
        if gain != (1 - 2 * self.votes[stage]) * self.continuation[stage]:
            raise ArithmeticError("One-vote payoff mismatch")
        return used, gain


@dataclass(frozen=True, slots=True)
class Advice:
    advance: bool
    matches: int
    value: int
    rotation_changed: bool
    value_changed: bool


@dataclass(frozen=True, slots=True)
class Memory:
    """Start a fresh memory per ordered stream of equal-sized comparisons.

    Stream membership and the provenance of the vote at a given prefix must
    be verified by the caller. Each completed case is appended exactly once
    in sequence. No revised decision is used to choose its training targets.
    """

    slots: int
    past: tuple[Episode, ...] = ()

    def __post_init__(self):
        _window((), self.slots, (0,))
        if type(self.past) is not tuple or len(self.past) > 512 or any(
            type(e) is not Episode or e.slots != self.slots or e.number != i
            for i, e in enumerate(self.past, 1)
        ):
            raise ValueError("Expected a contiguous stream with matching budgets")

    def complete(self, episode: Episode) -> Memory:
        return Memory(self.slots, self.past + (episode,))

    def advise(self, method: str, prefix: tuple[int, ...], vote: bool) -> Advice:
        """Use only the original vote, visible observations and closed history."""
        _window(prefix, self.slots, (1, 2, 3))
        if type(method) is not str or method not in (*METHODS, "rotated_hindsight") or type(vote) is not bool:
            raise ValueError("Unknown method or non-Boolean vote")
        stage = len(prefix) - 1
        examples = [e for e in self.past if e.reached > stage and e.votes[stage] == vote]
        values = [(e.hindsight if method.endswith("hindsight") else e.continuation)[stage]
                  for e in examples]
        matched = [i for i, e in enumerate(examples)
                   if method.startswith("stage_") or _signs(e.differences[:len(prefix)]) == _signs(prefix)]
        original = sum(values[i] for i in matched)
        permuted = values[-1:] + values[:-1] if method.startswith("rotated") else values
        value = sum(permuted[i] for i in matched)
        return Advice(value > 0 if value else vote, len(matched), value,
                      values != permuted, original != value)


@dataclass(frozen=True, slots=True)
class Decision:
    method: str
    advice: tuple[Advice, ...]
    changed: int | None
    used: int
    gain: int


def correction(memory: Memory, case: Episode, method: str) -> Decision:
    """Reconstruct one intervention without feeding it back into its own history."""
    if (type(memory) is not Memory or type(case) is not Episode or case.slots != memory.slots
            or case.number != len(memory.past) + 1):
        raise ValueError("Expected the next case")
    advice = []
    changed = None
    for stage in range(3):
        vote = case.votes[stage]
        advice.append(memory.advise(method, case.differences[:stage+1], vote))
        if advice[-1].advance != vote:
            changed = stage
            break
        if not vote:
            break
    used, gain = (case.used, 0) if changed is None else case.flip(changed)
    return Decision(method, tuple(advice), changed, used, gain)


def replay(memory: Memory, case: Episode) -> tuple[Decision, ...]:
    """Measure each original rule on the next case with the same past."""
    output = {method: correction(memory, case, method) for method in METHODS}
    for scope in ("", "stage_"):
        w, v = (output[scope + k] for k in ("continuation", "hindsight"))
        if w.used > v.used or any(a.advance > b.advance for a, b in zip(w.advice, v.advice)):
            raise ArithmeticError("Inconsistent continuation ordering")
    return tuple(output.values())
