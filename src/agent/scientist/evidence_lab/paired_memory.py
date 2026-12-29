"""Learning from delayed comparisons of literature retrieval methods, offline only.

The observations are anonymized utilities in millionths. Programs select a
memory partition, credit, weight, retrieval decision and self-review score.
No model provider, network, deployment or policy registry is used.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction as Q
from functools import lru_cache
import json
from math import isqrt

from .offline_replay import _data, _evaluate, _literal, _unique
from .return_policy import _expression


UNIT = 1_000_000
_VIEW = "a d s w f r o q b"
_MEMORY = "m n h k"
_CLOSED = "y z u v j t"
_FIELDS = {
    "partition": _VIEW,
    "credit": f"{_VIEW} {_MEMORY} {_CLOSED}",
    "weight": f"{_VIEW} {_MEMORY} {_CLOSED}",
    "choose": f"{_VIEW} {_MEMORY}",
    "approve": _VIEW,
}
FIELDS = tuple(_FIELDS)
_Vector = tuple[int, ...]


def _check(ok):
    if not ok:
        raise ValueError("Invalid offline decision or feedback")


def _integer(x):
    return type(x) is int and 0 <= x < 2**31


def _row(x, size):
    return type(x) is tuple and len(x) == size and all(type(v) is int and 0 <= v <= UNIT for v in x)


def _round_se(d):
    # Four paired differences. Round the standard error to nearest millionth.
    n = 4 * sum(t * t for t in d) - sum(d) ** 2
    i = isqrt(n // 48)
    midpoint = 12 * (2 * i + 1) ** 2
    return i + int(n > midpoint or (n == midpoint and i % 2))


def _average(d):
    return round(Q(sum(d), len(d)))


@dataclass(frozen=True, slots=True)
class Question:
    """One journal slot. Order is keep, offer, optional predecessor.

    origin and audit contain one four-observation vector per legal action.
    No later utility is a constructor argument. unit and slot check provenance
    and collisions only. Methods identify an ordered pair for pooling.
    """

    unit: int
    slot: int
    methods: _Vector
    origin: tuple[_Vector, ...]
    audit: tuple[_Vector, ...]

    def __post_init__(self):
        _check(_integer(self.unit) and _integer(self.slot))
        _check(type(self.methods) is tuple and 2 <= len(self.methods) <= 3)
        _check(all(_integer(i) for i in self.methods) and len(set(self.methods)) == len(self.methods))
        for packet in (self.origin, self.audit):
            _check(
                type(packet) is tuple
                and len(packet) == len(self.methods)
                and all(_row(group, 4) for group in packet)
            )

    def view(self, action: int) -> _Vector:
        _check(type(action) is int and 1 <= action < len(self.methods))
        return _features(self.origin, self.audit, action)


@lru_cache(maxsize=65_536)
def _features(earlier, audit, side):
    delta = tuple(x - y for x, y in zip(audit[side], audit[0], strict=True))
    prior = tuple(x - y for x, y in zip(earlier[side], earlier[0], strict=True))
    rival = (
        _average(tuple(x - y for x, y in zip(audit[3 - side], audit[0], strict=True)))
        if len(audit) == 3
        else 0
    )
    return (
        _average(prior),
        _average(delta),
        _round_se(delta),
        sum(z > 0 for z in delta) * (UNIT // 4),
        sum(z < 0 for z in delta) * (UNIT // 4),
        int(side == 2) * UNIT,
        rival,
        int(len(audit) == 3) * UNIT,
        _average(audit[0]),
    )


def _apply(expr, state):
    return round(UNIT * max(-1, min(1, _evaluate(expr, state))))


def _values(names, values):
    return {k: Q(v, UNIT) for k, v in zip(names.split(), values, strict=True)}


def _choose(values):
    return values.index(max(values))


@dataclass(frozen=True, slots=True, init=False)
class Program:
    """Validated symbolic update and decision functions, serialized as data."""

    trees: tuple

    def __init__(self, obj):
        _check(type(obj) is dict and obj.keys() == _FIELDS.keys() and all(type(k) is str for k in obj))
        trees = tuple(_expression(obj[k], frozenset(names.split()))[0] for k, names in _FIELDS.items())
        object.__setattr__(self, "trees", trees)

    @classmethod
    def decode(cls, strings):
        _check(type(strings) is dict and strings.keys() == _FIELDS.keys())
        obj = {}
        for k, names in _FIELDS.items():
            src = strings[k]
            _check(type(src) is str and 0 < len(src) <= 2400)
            src = src.strip()
            try:
                obj[k] = (
                    src
                    if src in names.split()
                    else json.loads(
                        src,
                        object_pairs_hook=_unique,
                        parse_int=_literal,
                        parse_float=_literal,
                        parse_constant=_literal,
                    )
                )
            except RecursionError as exc:
                raise ValueError("Excessive nesting") from exc
        return cls(obj)

    def export(self):
        return {k: _data(tree) for k, tree in zip(FIELDS, self.trees, strict=True)}

    def approve(self, question: Question):
        """Evaluate a successor on a separate audit with the incumbent's rule."""
        _check(type(question) is Question)
        return (
            0,
            *(
                _apply(self.trees[4], _values(_VIEW, question.view(side)))
                for side in range(1, len(question.methods))
            ),
        )


@dataclass(frozen=True, slots=True)
class Decision:
    question: Question
    scores: _Vector

    def __post_init__(self):
        _check(type(self.question) is Question and type(self.scores) is tuple)
        _check(
            len(self.scores) == len(self.question.methods)
            and self.scores[0] == 0
            and all(type(s) is int and abs(s) <= UNIT for s in self.scores)
        )

    @property
    def action(self):
        return _choose(self.scores)


# One journal contributes at most one unit of mass to a cell, however many
# offers it contains. Cells use either an ordered pair or a role and a learned
# bin. Within-journal weighting precedes combination across journals.
_Cell = tuple[int, int, int]


def _moments(totals):
    value, mass = totals
    return (round(value / mass), round(UNIT * mass / (mass + 4 * UNIT))) if mass else (0, 0)


@dataclass(frozen=True, slots=True)
class Memory:
    """A frozen state. A journal can contribute feedback exactly once per lineage."""

    program: Program
    units: frozenset[int] = frozenset()
    table: tuple[tuple[_Cell, Q, Q], ...] = ()

    def __post_init__(self):
        _check(
            type(self.program) is Program
            and type(self.units) is frozenset
            and all(map(_integer, self.units))
        )
        _check(type(self.table) is tuple and bool(self.units) == bool(self.table))
        seen = set()
        for item in self.table:
            _check(type(item) is tuple and len(item) == 3)
            cell, value, mass = item
            _check(type(cell) is tuple and len(cell) == 3 and all(type(x) is int for x in cell))
            kind, a, b = cell
            _check(
                (kind == 0 and _integer(a) and _integer(b) and a != b)
                or (kind == 1 and a in (1, 2) and -4 <= b <= 4)
            )
            _check(cell not in seen and type(value) is Q and type(mass) is Q)
            _check(0 <= mass <= len(self.units) * UNIT and abs(value) <= mass * UNIT)
            seen.add(cell)

    def _state(self, q, side, bank):
        info = _values(_VIEW, q.view(side))
        bucket = round(Q(4 * _apply(self.program.trees[0], info), UNIT))
        cells = ((0, q.methods[0], q.methods[side]), (1, side, bucket))
        values = tuple(v for cell in cells for v in bank.get(cell, (0, 0)))
        info.update(_values(_MEMORY, values))
        return info, cells

    def decide(self, questions: tuple[Question, ...]) -> tuple[Decision, ...]:
        """Reserve one wave against a single state. Terminal scores never enter."""
        _check(type(questions) is tuple and questions)
        bank = {k: _moments((v, w)) for k, v, w in self.table}
        seen = set()
        out = []
        for q in questions:
            _check(type(q) is Question and q.unit not in self.units and (q.unit, q.slot) not in seen)
            seen.add((q.unit, q.slot))
            scores = (
                0,
                *(
                    _apply(self.program.trees[3], self._state(q, j, bank)[0])
                    for j in range(1, len(q.methods))
                ),
            )
            out.append(Decision(q, scores))
        return tuple(out)

    def learn(self, decisions: tuple[Decision, ...], rewards: tuple[_Vector, ...]) -> Memory:
        """Close a whole wave once, checking the choices against this pre-update state.

        Each action receives its observed score on common later queries. Rewards
        are not input to the question, the policy partition or either decision.
        """
        _check(type(decisions) is tuple and all(type(d) is Decision for d in decisions))
        _check(type(rewards) is tuple and len(decisions) == len(rewards))
        _check(self.decide(tuple(d.question for d in decisions)) == decisions)
        bank = {k: _moments((v, w)) for k, v, w in self.table}
        grouped = defaultdict(list)
        units = set()
        for d, y in zip(decisions, rewards, strict=True):
            q = d.question
            units.add(q.unit)
            _check(_row(y, len(q.methods)))
            pick = d.action
            for j in range(1, len(q.methods)):
                info, cells = self._state(q, j, bank)
                info.update(
                    _values(
                        _CLOSED,
                        (
                            y[j] - y[0],
                            d.scores[j],
                            int(pick == j) * UNIT,
                            int(y[j] == max(y)) * UNIT,
                            max(y) - y[pick],
                            y[pick] - y[0],
                        ),
                    )
                )
                credit = _apply(self.program.trees[1], info)
                weight = max(0, _apply(self.program.trees[2], info))
                for cell in cells:
                    grouped[q.unit, cell].append((credit * weight, weight))
        totals = {k: (v, w) for k, v, w in self.table}
        for (_, cell), pairs in grouped.items():
            v, w = totals.get(cell, (Q(0), Q(0)))
            totals[cell] = (
                v + Q(sum(a for a, _ in pairs), len(pairs)),
                w + Q(sum(b for _, b in pairs), len(pairs)),
            )
        return Memory(self.program, self.units | units, tuple((k, *totals[k]) for k in sorted(totals)))


@dataclass(frozen=True, slots=True)
class Lineage:
    """One offline journal's stack of accepted learning rules.

    The root has position zero. Position identifies the submission, not the
    number of approvals. Repeated and failed submissions consume an opportunity.
    The current rule always scores the next submission. Only an installed
    replacement can judge a later proposal.
    """

    versions: tuple[tuple[int, Program], ...]
    turn: int = 0
    unit: int | None = None

    def __post_init__(self):
        _check(type(self.versions) is tuple and self.versions and _integer(self.turn))
        _check(self.unit is None or _integer(self.unit))
        last = -1
        used = set()
        for entry in self.versions:
            _check(type(entry) is tuple and len(entry) == 2)
            n, program = entry
            _check(
                _integer(n)
                and last < n <= self.turn
                and type(program) is Program
                and program not in used
            )
            last = n
            used.add(program)
        _check(self.versions[0][0] == 0)

    @classmethod
    def start(cls, root: Program):
        return cls(((0, root),))

    @property
    def current(self):
        return self.versions[-1]

    @property
    def previous(self):
        return self.versions[-2] if len(self.versions) > 1 else None

    def consider(self, proposal: Program | None, evidence: Question | None):
        """Return a new stack, action label and scores. No input is modified."""
        _check(proposal is None or type(proposal) is Program)
        n, actor = self.current
        versions = self.versions
        next_turn = self.turn + 1
        scores = None
        if proposal is None or proposal == actor:
            _check(evidence is None)
            status = "failed" if proposal is None else "repeat"
        else:
            earlier = self.previous
            ids = (n, next_turn) + (() if earlier is None else (earlier[0],))
            _check(type(evidence) is Question and evidence.methods == ids)
            _check(self.unit is None or evidence.unit == self.unit)
            if earlier and earlier[1] == proposal:
                _check(all(v[1] == v[2] for v in (evidence.origin, evidence.audit)))
            scores = actor.approve(evidence)
            # Prevent reinstalling an entry still on the stack. The nearest
            # predecessor remains eligible through the explicit restore action.
            if any(proposal == p for _, p in versions):
                scores = (0, None, *scores[2:])
            pick = max((i for i, x in enumerate(scores) if x is not None), key=lambda i: scores[i])
            status = ("keep", "install", "restore")[pick]
            if pick == 1:
                versions += ((next_turn, proposal),)
            elif pick == 2:
                versions = versions[:-1]
        unit = self.unit if evidence is None else evidence.unit
        return Lineage(versions, next_turn, unit), status, scores
