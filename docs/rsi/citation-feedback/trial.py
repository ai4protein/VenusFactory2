"""Common menus, split evidence and adaptation. No outcomes from test journals in this module."""

from dataclasses import dataclass
from fractions import Fraction as Q
from pathlib import Path
import sys

from retrieval import RANGE
from transport import HERE, need

ROOT = HERE.parents[2]
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))
from agent.scientist.evidence_lab.paired_memory import (  # noqa: E402
    Lineage as Lineage,
    Memory,
    Program,
    Question,
    UNIT as UNIT,
)

need(Path(sys.modules[Program.__module__].__file__).resolve().is_relative_to(SRC))
ACTION = ("keep", "install", "restore")
CHANNELS = ("aligned", "rotated", "empty")
INITIAL = Program(
    dict(
        partition="d",
        credit="y",
        weight=1,
        choose=["add", "d", ["mul", 0.5, ["mul", "m", "n"]]],
        approve="d",
    )
)


def menu(sign=1):
    """Balanced challenges: start, initial rival, new offer. Four strata of six."""
    need(sign in (1, -1))
    offsets = ((1, 2), (2, 5), (3, 7)) if sign == 1 else ((7, 4), (6, 4), (5, 7))
    return tuple(
        (m, (m + x) % 8, (m + y) % 8)
        for g in range(4)
        for k, (x, y) in enumerate(offsets)
        for m in RANGE
        if (m + k) % 4 == g
    )


PRIMARY = menu()
UNSEEN = menu(-1)


def mean(values):
    return round(Q(sum(values), len(values)))


def cycle(ids):
    ids = tuple(ids)
    need(len(set(ids)) == len(ids) > 1)
    return dict(zip(ids, ids[1:] + ids[:1], strict=True))


def subset(panel, indices):
    return tuple(panel[m] for m in indices)


def offers(unit, origin, audit, slate=PRIMARY):
    items = []
    for slot, (start, next_one, new) in enumerate(slate):
        installed = sum(origin[next_one]) > sum(origin[start])
        methods = (next_one, new, start) if installed else (start, new)
        items.append(Question(unit, slot, methods, subset(origin, methods), subset(audit, methods)))
    return tuple(items)


def later(items, panel):
    """One utility per legal action, in the order fixed at decision time."""
    values = tuple(mean(v) for v in panel)
    return tuple(subset(values, q.methods) for q in items)


@dataclass(frozen=True)
class Training:
    batches: tuple

    def adapt(self, program, channel):
        need(channel in CHANNELS)
        state = Memory(program)
        if channel != "empty":
            for questions, aligned, rotated in self.batches:
                choices = state.decide(questions)
                state = state.learn(choices, aligned if channel == "aligned" else rotated)
        return state


def prepare(data, batches):
    """Calibration rotation changes B2 outcomes only, keeping method identities intact."""
    training = []
    seen = set()
    for ids in batches:
        donors = cycle(ids)
        need(not seen.intersection(ids))
        seen.update(ids)
        items = []
        observed = []
        sham = []
        for j in ids:
            need(len(data[j]) == 4)
            qs = offers(j, data[j][0], data[j][1])
            items.extend(qs)
            observed.extend(later(qs, data[j][3]))
            sham.extend(later(qs, data[donors[j]][3]))
        training.append((tuple(items), tuple(observed), tuple(sham)))
    need(len(training) == 4)
    return Training(tuple(training))


def observe(data, ids):
    """Explicitly project to A1, A2 and B1. No model receives the original dictionary."""
    need(len(set(ids)) == len(ids) > 1)
    return {j: tuple(data[j][k] for k in range(3)) for j in ids}


def trials(observed, source="separate", slate=PRIMARY):
    need(all(len(p) == 3 for p in observed.values()))
    need(source in ("separate", "reused", "recent", "other"))
    donors = cycle(observed)
    result = {}
    for j, (initial, follow, recent) in observed.items():
        audit = dict(separate=follow, reused=initial, recent=recent, other=observed[donors[j]][1])[
            source
        ]
        result[j] = offers(j, initial, audit, slate)
    return result


def predict(state, questions):
    return {j: tuple(d.action for d in state.decide(qs)) for j, qs in questions.items()}


def chosen(qs, actions):
    return tuple(q.methods[i] for q, i in zip(qs, actions, strict=True))


def values(qs, actions, panel):
    select = chosen(qs, actions)
    return tuple(
        tuple(mean(tuple(panel[m][i] for m in select[k : k + 6])) for k in range(0, 24, 6))
        for i in range(4)
    )
