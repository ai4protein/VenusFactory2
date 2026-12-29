"""Make adaptation, selector and intervention decisions without a target outcome."""

from dataclasses import dataclass
from functools import lru_cache

from eval_inputs import CLASSES
import controls
import succession as guides
from transport import digest, need, pack
import trial
from valuation import GAP, SLOTS

DIRECT = {
    "adapted": ("aligned", "primary"),
    "cold": ("empty", "primary"),
    "rotated": ("rotated", "primary"),
    "reused": ("aligned", "reused"),
    "other": ("aligned", "other"),
    "recent": ("aligned", "recent"),
    "held": ("aligned", "held"),
    "reverse": ("aligned", "reverse"),
}
GATES = ("approval", "stale_gate")
NORMAL = ("adapted", "cold", "approval")


def digits(values, width, high):
    need(len(values) == width and all(type(v) is int and 0 <= v <= high for v in values))
    return "".join(map(str, values))


def options(items):
    need(len(items) == SLOTS)
    return [digits(q.methods, len(q.methods), 7) for q in items]


def choices(values):
    return digits(values, SLOTS, 2)


def recorded(states):
    """Store both rival scores. Keeping scores zero by construction."""
    result = []
    for scores in states:
        need(len(scores) in (2, 3) and scores[0] == 0)
        result.append(scores[1:])
    need(len(result) == SLOTS)
    return result


def reset(previous, current, lever):
    changed = current.export()
    changed[lever] = previous.export()[lever]
    return trial.Program(changed)


def cross(update, decision):
    return reset(decision, update, "choose")


def omitted_indices(batch, state, questions, rewards, action):
    decisions = state.decide(questions)
    missed = tuple(
        i
        for i, (d, v) in enumerate(zip(decisions, rewards, strict=True))
        if d.action == action and max(v) - v[action] >= GAP
    )

    def key(idx):
        q = questions[idx]
        return digest(pack(["journal-transfer", "omission", batch, q.unit, q.slot]))

    order = sorted(range(len(questions)), key=key)
    return decisions, missed, tuple(sorted(order[: len(missed)]))


def omit(state, decisions, outcomes, indices):
    """Select the surviving updates after, never before, all choices are made."""
    drop = set(indices)
    need(len(drop) == len(indices) and drop <= set(range(len(decisions))))
    pairs = [pair for i, pair in enumerate(zip(decisions, outcomes, strict=True)) if i not in drop]
    if not pairs:
        return state
    return state.learn(*zip(*pairs, strict=True))


def ablate(training, program, action):
    """The matched deletion version also decides anew after its state diverges."""
    need(type(action) is int and 0 <= action < 3)
    model = control = trial.Memory(program)
    log = []
    for t, (questions, correct, _) in enumerate(training.batches):
        decisions, targeted, matched = omitted_indices(t, model, questions, correct, action)
        reference = control.decide(questions)
        model = omit(model, decisions, correct, targeted)
        control = omit(control, reference, correct, matched)
        log.append([targeted, matched])
    return model, control, log


@dataclass(frozen=True)
class Table:
    picks: dict
    scores: dict | None


def retrieval(state, questions, scores):
    if not scores:
        return Table(trial.predict(state, questions), None)
    rows = {j: state.decide(q) for j, q in questions.items()}
    return Table(
        {j: tuple(d.action for d in ds) for j, ds in rows.items()},
        {j: recorded(d.scores for d in ds) for j, ds in rows.items()},
    )


def approval(program, probes, save):
    if not save:
        return Table(guides.apply_gate(program, probes), None)
    table = {}
    scores = {}
    for j, qs in probes.items():
        row = tuple(program.approve(q) for q in qs)
        table[j] = tuple(s.index(max(s)) for s in row)
        scores[j] = recorded(row)
    return Table(table, scores)


class Context:
    """The common roster of choices is determined independently of all proposals."""

    def __init__(self, evidence):
        self.targets = evidence.targets
        self.extra = evidence.extra
        need(set(evidence.data) == set(CLASSES))
        expected = set(self.targets)
        learn = [j for v in evidence.batches for j in v]
        need(len(learn) == len(set(learn)) and not expected.intersection(learn))
        for data in evidence.data.values():
            need(set(data) == expected.union(learn))
            need(all(len(data[j]) == 3 for j in self.targets))
        if self.extra is not None:
            need(set(self.extra) == expected and all(len(v) == 8 for v in self.extra.values()))
        self.practice = {k: trial.prepare(v, evidence.batches) for k, v in evidence.data.items()}
        view, rev = (trial.observe(evidence.data[k], self.targets) for k in CLASSES)
        self.view = view
        self.questions = dict(
            primary=trial.trials(view),
            held=trial.trials(view, slate=trial.UNSEEN),
            reverse=trial.trials(rev),
        )
        for key in ("reused", "recent", "other"):
            changed = trial.trials(view, source=key)
            for j in self.targets:
                need(options(changed[j]) == options(self.questions["primary"][j]))
            self.questions[key] = changed
        batch = self.practice["mrr"]
        primary = self.questions["primary"]
        self.bank = controls.select(batch, primary)
        self.gates = {
            k: guides.common(primary, self.bank, view, trial.UNSEEN, s)
            for k, s in zip(GATES, ("fresh", "stale"), strict=True)
        }
        for j in self.targets:
            need(options(self.gates["approval"][j]) == options(self.gates["stale_gate"][j]))

        # Caches belong to this one experimental context. No state is shared
        # between masked and original runs or across different curricula.
        self.adapt = lru_cache(maxsize=48)(self._adapt)
        self.pick = lru_cache(maxsize=96)(self._pick)
        self.judge = lru_cache(maxsize=48)(self._judge)

    def comparisons(self, j):
        return dict(
            unit=j,
            primary=options(self.questions["primary"][j]),
            held=options(self.questions["held"][j]),
            reverse=options(self.questions["reverse"][j]),
            approval=options(self.gates["approval"][j]),
            selectors={k: choices(self.bank[k][j]) for k in controls.ALL_RULES},
        )

    def _adapt(self, p, channel, rank):
        return self.practice[rank].adapt(p, channel)

    def _pick(self, p, name):
        channel, menu = DIRECT[name]
        state = self.adapt(p, channel, "reverse" if menu == "reverse" else "mrr")
        result = retrieval(state, self.questions[menu], name == "adapted")
        if p == trial.INITIAL and name == "adapted":
            need(result.picks == self.bank["root"])
        return result

    def _judge(self, p, name):
        return approval(p, self.gates[name], name == "approval")

    def evaluate(self, p, name):
        # A retrieval action does not depend on the approval expression.
        # Approval cannot access memory, credit, partition or choice.
        if name in GATES:
            return self.judge(reset(p, trial.INITIAL, "approve"), name)
        return self.pick(reset(trial.INITIAL, p, "approve"), name)

    def ablations(self, p):
        records = {}
        picks = {}
        for role, label in enumerate(trial.ACTION):
            test, control, log = ablate(self.practice["mrr"], p, role)
            if all(not excluded for excluded, _ in log):
                need(test == control == self.practice["mrr"].adapt(p, "aligned"))
            records[label] = log
            picks[label] = [
                trial.predict(state, self.questions["primary"]) for state in (test, control)
            ]
        return picks, records

    def clear(self):
        self.adapt.cache_clear()
        self.pick.cache_clear()
        self.judge.cache_clear()


def table(ctx, p, names=NORMAL):
    return {k: ctx.evaluate(p, k) for k in names}


def selection(tables, j):
    return {k: choices(v.picks[j]) for k, v in tables.items()}


def interventions(ctx, writer, versions):
    resets = []
    for g, (offered, lever) in enumerate(zip(writer.offers, writer.levers, strict=True), 1):
        need((offered is None) == (lever is None))
        resets.append(
            None if offered is None else table(ctx, reset(versions[g - 1], offered, lever))
        )
    hybrids = {
        k: table(ctx, cross(versions[u], versions[c]), ("adapted", "cold", "rotated"))
        for k, u, c in (("update2_choice3", 2, 3), ("update3_choice2", 3, 2))
    }
    deleted, log = ctx.ablations(versions[4])
    return resets, hybrids, deleted, log


def per_journal(j, resets, hybrids, deleted):
    return dict(
        reset=[None if t is None else selection(t, j) for t in resets],
        hybrid={k: selection(v, j) for k, v in hybrids.items()},
        omitted={k: [choices(a[j]), choices(b[j])] for k, (a, b) in deleted.items()},
    )
