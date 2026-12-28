"""Opt-in offline decisions about entire active screening programs.

A history prepares the next offer. A pilot commits the program to execute.
Only a separate audit advances the version stack and releases the error
for the *next* offer. The caller provides triplet identifiers in order
and is responsible for assigning disjoint documents to those identifiers.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction as Q

from .active_screening import Program

HOLD, ACCEPT, ROLLBACK = range(3)
Score = tuple[Q, Q, Q, Q]


def _need(ok):
    if not ok:
        raise ValueError("Invalid program trial, observation or action")


def total(score: Score) -> Q:
    return sum(score[:3])


def _best(values):
    # Stable choice: hold, then accept, then restore.
    return max((i for i, v in enumerate(values) if v is not None), key=values.__getitem__)


@dataclass(frozen=True, slots=True)
class Batch:
    """Values must match the full ordered menu and the next observation index."""
    block: int
    index: int
    programs: tuple[Program | None, ...]
    values: tuple[Score | None, ...]

    def __post_init__(self):
        _need(all(type(i) is int and i >= 0 for i in (self.block, self.index)))
        _need(type(self.programs) is type(self.values) is tuple)
        _need(len(self.programs) == len(self.values) == 3 and self.programs[0] is not None)
        present = []
        for p, v in zip(self.programs, self.values):
            if p is None:
                _need(v is None)
                continue
            _need(type(p) is Program and p not in present)
            present.append(p)
            _need(type(v) is tuple and len(v) == 4)
            _need(all(type(y) is Q and 0 <= y <= 2 for y in v) and v[-1] <= 1)

    def totals(self):
        return tuple(None if v is None else total(v) for v in self.values)


@dataclass(frozen=True, slots=True)
class Event:
    """A closed decision. The witness for a harmful switch is its prior incumbent."""
    pilot: Batch
    audit: Batch
    choice: int

    def __post_init__(self):
        a, b = self.pilot, self.audit
        _need(type(a) is type(b) is Batch and a.programs == b.programs)
        _need(a.block == b.block and a.index % 2 == 0 and b.index == a.index+1)
        _need(type(self.choice) is int and self.choice in (HOLD, ACCEPT, ROLLBACK))
        _need(a.programs[self.choice] is not None)

    @property
    def alternative(self):
        if self.choice != HOLD or all(p is None for p in self.audit.programs[1:]):
            return HOLD
        return _best((None, *self.audit.totals()[1:]))

    @property
    def gap(self) -> Q:
        values = self.audit.totals()
        return max(Q(), values[self.alternative]-values[self.choice])

    @property
    def regret(self) -> Q:
        values = self.audit.totals()
        return values[_best(values)]-values[self.choice]


def _repair(donor: Program, prior: Event):
    """Interpolate one or two modules. A size violation falls back to a graft."""
    q = round(1_000_000*prior.gap/(1+prior.gap))
    if not q:
        return donor, 0
    left, right = prior.choice, prior.alternative
    scores = prior.audit.values
    target = scores[right][2]-scores[left][2]
    keys = ("edit", "gate") if target > prior.gap-target else ("sample",)
    rejected = prior.audit.programs[left].export()
    better = prior.audit.programs[right].export()
    data = donor.export()
    fallbacks = 0
    for key in keys:
        if better[key] == rejected[key] or better[key] == data[key]:
            continue
        mixed = ["add", ["mul", (1_000_000-q)/1_000_000, data[key]],
                 ["mul", q/1_000_000, better[key]]]
        data[key] = mixed
        try:
            Program(data)
        except ValueError:
            # The inputs are already validated. Combining them can exceed
            # the per-component depth or size limits.
            data[key] = better[key]
            fallbacks += 1
    return Program(data), fallbacks


def _correction(program, event):
    if event is None or not event.gap:
        return Q()
    a = event.audit.programs[event.choice]
    b = event.audit.programs[event.alternative]
    matches = [int(p == y)-int(p == x) for p,x,y in zip(program.trees, a.trees, b.trees) if x != y]
    _need(bool(matches))
    return event.gap*sum(matches)/(2*len(matches))


@dataclass(frozen=True, slots=True)
class History:
    root: Program
    block: int
    events: tuple[Event, ...] = ()

    def __post_init__(self):
        _need(type(self.root) is Program and type(self.block) is int and self.block >= 0)
        _need(type(self.events) is tuple)
        self._stack()

    def _stack(self):
        stack = [self.root]
        for index, event in enumerate(self.events):
            _need(type(event) is Event and event.pilot.index == 2*index)
            hold, offer, previous = event.pilot.programs
            _need(event.pilot.block == self.block and hold == stack[-1] and offer not in stack)
            _need(previous == (stack[-2] if len(stack)>1 else None))
            if event.choice == ACCEPT:
                stack.append(offer)
            elif event.choice == ROLLBACK:
                stack.pop()
        return tuple(stack)

    @property
    def stack(self):
        return self._stack()

    def offer(self, donor: Program, *, generate=True, approve=True, reassigned=None):
        """Reassignment is an experimental control on a matching earlier menu."""
        return Trial(self, donor, generate, approve, reassigned)


@dataclass(frozen=True, slots=True)
class Trial:
    history: History
    donor: Program
    generate: bool
    approve: bool
    reassigned: Event | None = None

    def __post_init__(self):
        _need(type(self.history) is History and type(self.donor) is Program)
        _need(type(self.generate) is type(self.approve) is bool)
        if self.reassigned is not None:
            alt = self.reassigned
            _need(type(alt) is Event and bool(self.history.events))
            ref = self.history.events[-1]
            _need(alt.choice == ref.choice and alt.pilot.index == ref.pilot.index)
            _need(alt.pilot.programs == ref.pilot.programs and alt.pilot.block != ref.pilot.block)

    @property
    def prior(self):
        if self.reassigned is not None:
            return self.reassigned
        return self.history.events[-1] if self.history.events else None

    @property
    def revision(self):
        if self.generate and self.prior is not None:
            return _repair(self.donor, self.prior)
        return self.donor, 0

    @property
    def programs(self):
        stack = self.history.stack
        candidate, _ = self.revision
        return (stack[-1], candidate if candidate not in stack else None,
                stack[-2] if len(stack)>1 else None)

    def decide(self, pilot: Batch, *, disable_return=False, assign=None):
        """The label-free assignment argument is for controlled forks only."""
        return Decision(self, pilot, disable_return, assign)


@dataclass(frozen=True, slots=True)
class Decision:
    trial: Trial
    pilot: Batch
    disable_return: bool
    assign: int | None

    def __post_init__(self):
        _need(type(self.trial) is Trial and type(self.pilot) is Batch)
        _need(type(self.disable_return) is bool)
        a, b = self.pilot, self.trial
        _need(a.index == 2*len(b.history.events) and a.block == b.history.block)
        _need(a.programs == b.programs)
        if self.assign is not None:
            _need(type(self.assign) is int and self.assign in (HOLD, ACCEPT, ROLLBACK))
            _need(a.programs[self.assign] is not None)
            _need(not (self.disable_return and self.assign == ROLLBACK))

    @property
    def votes(self):
        signal = self.trial.prior if self.trial.approve else None
        return tuple(None if p is None else score + _correction(p, signal)
                     for p,score in zip(self.pilot.programs, self.pilot.totals()))

    @property
    def choice(self):
        if self.assign is not None:
            return self.assign
        return _best(self.votes[:2] if self.disable_return else self.votes)

    @property
    def selected(self):
        return self.pilot.programs[self.choice]

    def close(self, audit: Batch):
        current = self.trial.history
        event = Event(self.pilot, audit, self.choice)
        return History(current.root, current.block, current.events+(event,))
