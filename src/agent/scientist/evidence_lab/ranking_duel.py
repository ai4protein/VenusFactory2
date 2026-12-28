"""Budgeted ranking changes, learned from explicit disagreements only.

Offline. Supply a pool of ranks to decide(), request the two specified
labels in order, then call observe(). No evaluator or persistence here.
"""

from dataclasses import dataclass
from fractions import Fraction

from .reading_editor import Pool, Rule, Vector

PRIOR = (2, 6, 2, 3, 1, 6)
EMPTY = (0,) * 6
JOINT = Rule((0, 0, 0, 0, 0, 120))
ARMS = ("full", "cold", "generate", "approve", "unconditional",
        "constant", "no_return", "never", "always")


def _check(valid: bool) -> None:
    if not valid:
        raise ValueError("Invalid ranking comparison")


def _vector(v: Vector) -> bool:
    return type(v) is tuple and len(v) == 6 and all(
        type(e) is int and abs(e) <= 7 for e in v)


def _dot(left: Vector, right: Vector) -> int:
    return sum(a*b for a, b in zip(left, right, strict=True))


def _scale(values: Vector, factor: int) -> Vector:
    return tuple(factor*v for v in values)


def _difference(pool: Pool, i: int, j: int) -> Vector:
    return tuple(a-b for a, b in zip(pool.ranks[i], pool.ranks[j], strict=True))


def _normalize(scores: Vector) -> Rule:
    total = sum(scores)
    parts = [divmod(120*s, total) for s in scores]
    order = sorted(range(6), key=lambda j: -parts[j][1])
    extra = order[:120-sum(q for q, _ in parts)]
    return Rule(tuple(q + int(j in extra) for j, (q, _) in enumerate(parts)))


def _sign(delta: int) -> int:
    return (delta > 0) - (delta < 0)


@dataclass(frozen=True)
class Probe:
    """A measured alternative minus hold. The decision may have been hold."""

    move: str
    prior_cue: Vector
    contrast: Vector
    outcome: int
    held: bool

    def __post_init__(self):
        _check(self.move in ("A", "R") and type(self.held) is bool)
        _check(_vector(self.prior_cue) and _vector(self.contrast))
        _check(all(self.contrast))
        _check(type(self.outcome) is int and abs(self.outcome) <= 1)

    @property
    def sign(self) -> int:
        return _sign(_dot(self.contrast, PRIOR))

    @property
    def count(self) -> int:
        return sum(c > 0 for c in self.contrast)

    @property
    def mistake(self) -> bool:
        return self.outcome > 0 if self.held else self.outcome < 0

    @property
    def signal(self) -> Vector:
        return _scale(self.contrast, self.outcome)


@dataclass(frozen=True)
class Memory:
    records: tuple[Probe, ...] = ()

    def __post_init__(self):
        _check(type(self.records) is tuple and all(type(p) is Probe for p in self.records))

    def draft(self, cue: Vector, *, conditional: bool = True) -> Rule:
        """Generate one new ranking, with an explicit mass constraint."""
        _check(_vector(cue) and type(conditional) is bool)
        terms = [(1 + int(conditional and _dot(p.prior_cue, cue) > 0), p.signal)
                 for p in self.records]
        count = 2 + sum(w for w, _ in terms)
        scores = tuple(max(1, (b+x)*count + 3*sum(w*y[j] for w, y in terms))
                       for j, (b, x) in enumerate(zip(PRIOR, cue, strict=True)))
        return _normalize(scores)

    def vote(self, move: str, contrast: Vector) -> Fraction:
        _check(move in ("A", "R") and _vector(contrast) and all(contrast))
        d = _dot(PRIOR, contrast)
        count = sum(c > 0 for c in contrast)
        n, s = 3, 0
        for record in self.records:
            if record.move == move:
                w = 1 + int(record.sign == _sign(d)) + int(record.count == count)
                n += w
                s += w * record.outcome
        return d + Fraction(40*s, n)


@dataclass(frozen=True)
class Learner:
    """Persistent versions. A frozen memory can still drive changing actions."""

    stack: tuple[Rule, ...] = (JOINT,)
    cue: Vector = EMPTY
    memory: Memory = Memory()

    def __post_init__(self):
        _check(type(self.stack) is tuple and self.stack and self.stack[0] == JOINT)
        _check(all(type(v) is Rule for v in self.stack))
        _check(_vector(self.cue) and type(self.memory) is Memory)

    def decide(self, pool: Pool, *, arm: str = "full", allow: bool = True) -> "Decision":
        _check(type(pool) is Pool and arm in ARMS and type(allow) is bool)
        generator = Memory() if arm in ("cold", "approve", "constant") else self.memory
        approver = Memory() if arm in ("cold", "generate", "constant") else self.memory
        draft = generator.draft(EMPTY if arm == "constant" else self.cue,
                                conditional=arm != "unconditional")
        anchor = JOINT.choose(pool)[0]
        versions = [("H", self.stack[-1])]
        if len(self.stack) > 1 and arm != "no_return":
            versions.append(("R", self.stack[-2]))
        versions.append(("A", draft))
        options = []
        for move, rule in versions:
            runner = next(i for i in rule.choose(pool) if i != anchor)
            if any(other.runner == runner for other in options):
                continue
            score = (approver.vote(move, _difference(pool, runner, options[0].runner))
                     if options else Fraction())
            options.append(Option(move, runner, score))
        return Decision(self, pool, arm, draft, anchor, tuple(options), allow)


@dataclass(frozen=True)
class Option:
    action: str
    runner: int
    vote: Fraction


@dataclass(frozen=True)
class Decision:
    before: Learner
    pool: Pool
    arm: str
    draft: Rule
    anchor: int
    options: tuple[Option, ...]
    allow: bool

    @property
    def best_move(self) -> Option | None:
        return max(self.options[1:], key=lambda x: x.vote, default=None)

    @property
    def selected(self) -> Option:
        return max(self.options, key=lambda x: x.vote)

    @property
    def after(self) -> tuple[Rule, ...]:
        stack = self.before.stack
        if self.selected.action == "R":
            return stack[:-1]
        if self.selected.action == "A":
            return stack + (self.draft,)
        return stack

    @property
    def probe(self) -> bool:
        move = self.best_move
        return (self.allow and move is not None and self.arm != "never" and
                (self.arm == "always" or abs(move.vote) <= 12))

    @property
    def application(self) -> tuple[int, int]:
        return self.anchor, self.selected.runner

    @property
    def read(self) -> tuple[int, int]:
        if not self.probe:
            return self.application
        # The selected list can differ from holding in one position only.
        return self.selected.runner, (self.options[0].runner if self.selected.action != "H"
                                      else self.best_move.runner)

    def observe(self, labels: tuple[int, int], *, freeze: bool = False) -> "Observation":
        _check(type(freeze) is bool and type(labels) is tuple and len(labels) == 2)
        _check(all(type(bit) is int and bit in (0, 1) for bit in labels))
        cue = _scale(_difference(self.pool, *self.read), labels[0] - labels[1])
        record = None
        memory = self.before.memory
        if self.probe:
            held = self.selected.action == "H"
            move = self.best_move
            contrast = _difference(self.pool, move.runner, self.options[0].runner)
            result = labels[1] - labels[0] if held else labels[0] - labels[1]
            record = Probe(move.action, self.before.cue, contrast, result, held)
            if not freeze:
                memory = Memory(memory.records + (record,))
        return Observation(Learner(self.after, cue, memory), record)


@dataclass(frozen=True)
class Observation:
    learner: Learner
    record: Probe | None
