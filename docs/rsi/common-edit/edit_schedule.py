"""Isolated numerical message builder for common-start indexing revisions."""
from dataclasses import dataclass

from literature_http import HERE, need, pack, read, sha
from abstract_metadata import order
import casebooks as cases
import read_casebooks as replay
import teaching as t

POLICIES = cases.ARMS
TEXT = HERE / "writer.md"
LIMIT = 24000
SLOTS = 216


@dataclass(frozen=True, slots=True)
class Task:
    block: int
    arm: str
    edit: int

    def __post_init__(self):
        need(type(self.block) is type(self.edit) is int and self.block in t.BLOCKS)
        need(self.edit in (1, 2) and self.arm in POLICIES)

    @property
    def key(self):
        return f"rev26-{self.block:02}-{self.arm}-{self.edit}"


def batches():
    for edit in (1, 2):
        blocks = sorted(t.BLOCKS, key=lambda b: order("write_order", edit, b))
        history = sorted(POLICIES, key=lambda a: order("condition_order", edit, a))
        for q, block in enumerate(blocks):
            jobs = [None] * 9
            for j, name in enumerate(history):
                u, v = divmod(j, 3)
                d, s = divmod(q, 3)
                row, col = ((u, v), (v, u), (u + v, u + 2*v), (u + 2*v, u + v))[d]
                position = 3 * ((row + s) % 3) + ((col + s) % 3)
                need(jobs[position] is None)
                jobs[position] = Task(block, name, edit)
            for k in (0, 3, 6):
                yield tuple(jobs[k:k + 3])


def payload(edit, current, menu, priors, fixed, comparisons):
    need(edit in (1, 2) and type(current) is t.p.Rule and len(menu) == len(priors) == 6)
    need(menu[0] == t.p.INITIAL and len(comparisons) == 6)
    need(edit != 1 or current == t.p.INITIAL)
    need(edit != 2 or current == (menu[2] or t.p.INITIAL))
    need(all((m is None) == (v is None) and (v is None or type(v) is int and 0 <= v <= 1000)
             for m, v in zip(menu, priors, strict=True)))
    need(set(fixed) == {"counts", "mean", "single", "reference"})
    return dict(edit=edit, original=t.p.INITIAL.export(), current=current.export(),
                offers=[m.rank.encode() if m else None for m in menu[1:]], priors=priors, fixed=fixed,
                examples=cases.message(comparisons))


def numerical(value):
    if isinstance(value, (tuple, list)):
        for entry in value:
            numerical(entry)
        return
    need(value is None or type(value) is int and -1000 <= value <= 2400)


def prompt(body, opening):
    need(set(body) == {"edit", "original", "current", "offers", "priors", "fixed", "examples"})
    need(t.p.Rule.parse(body["original"]) == t.p.INITIAL)
    need(t.p.Rule.parse(body["current"]).export() == body["current"])
    need(set(body["fixed"]) == {"counts", "mean", "single", "reference"})
    for column in body["fixed"].values():
        numerical(column)
    for col in ("edit", "priors", "examples"):
        numerical(body[col])
    for r in body["offers"]:
        if r is not None:
            need(t.p.Polynomial.parse("rank", r).encode() == r)
    text = opening + "\n" + pack(body).decode("ascii")
    need(text.isascii() and len(text) <= LIMIT)
    return text


class Material:
    """Pure numerical training state, shared only for deterministic scores and readback."""

    def __init__(self, training, books, replay_history, data, opening=None):
        lessons, self.programs, self.rules, self.choices = data
        self.base = training["controls"]
        self.fixed = self.base["fixed"]
        self.receipts = books["selections"]
        self.reference = replay_history
        self.opening = read(TEXT).decode("ascii") if opening is None else opening
        self.fit = t.fit_articles(lessons["fit"])
        self.wave = t.Scores(self.fit, lessons["second"])
        self.priors = {}

    def appendix(self, job, first=()):
        need(type(job) is Task and type(first) is tuple and len(first) == job.edit - 1)
        b, arm = job.block, job.arm
        writer = first[0] if first and first[0] is not None else t.p.INITIAL
        menu = t.offers(self.programs, b, first)
        if job.edit == 1:
            selected = self.choices[b][arm]
            need(pack(cases.receipt(selected)) == pack(self.receipts[b][arm]))
        else:
            policy = first[0].select if first[0] is not None else self.rules[b][arm]
            candidates, _ = cases.pool(self.wave, menu, writer)
            selected = cases.select(candidates, policy)
            raw = (None if first[0] is None else first[0].export(),)
            bank = self.reference.read(self.base, b, raw)[0]
            expected, message = replay.highest(bank, policy.encode() if policy is not None else None)
            need(pack(cases.receipt(selected)) == pack(expected))
            need(pack(cases.message(selected)) == pack(message))
        for program in menu:
            if program and program.rank not in self.priors:
                value = t.lists.prior(program.rank, self.fit)
                need(value == replay.alt.fitting_precision(program.rank.encode(), self.reference.fit))
                self.priors[program.rank] = value
        priors = tuple(None if r is None else self.priors[r.rank] for r in menu)
        return payload(job.edit, writer, menu, priors, self.fixed, selected), cases.receipt(selected)


class Assignments:
    def __init__(self, source):
        self.source = source
        self.jobs = tuple(batches())
        need(len(self.jobs) == 72 and len({z.key for row in self.jobs for z in row}) == SLOTS)
        self.index, self.proposals, self.examples = 0, {}, {}
        self.shared, self.messages = {}, {}

    def next(self):
        need(0 <= self.index < len(self.jobs))
        batch = []
        for job in self.jobs[self.index]:
            earlier = (self.proposals[job.block, job.arm, 1],) if job.edit == 2 else ()
            if job.key not in self.messages:
                data, record = self.source.appendix(job, earlier)
                if job.edit == 1:
                    other = pack({k: v for k, v in data.items() if k != "examples"})
                    need(self.shared.setdefault(job.block, other) == other)
                message = prompt(data, self.source.opening)
                self.messages[job.key] = message
                self.examples[job.key] = dict(record, request=sha(message.encode()))
            batch.append((job, self.messages[job.key]))
        return tuple(batch)

    def accept(self, rows):
        need(len(rows) == 3)
        ready = {}
        for (job, text), row in zip(self.next(), rows, strict=True):
            need(job.key == row["case"] and sha(text.encode()) == row["request"])
            need(row["status"] in ("valid", "invalid_expression", "failed_delivery"))
            need((row["rule"] is None) == (row["status"] != "valid"))
            rule = None if row["rule"] is None else t.p.Rule.parse(row["rule"])
            need(rule is None or rule.export() == row["rule"])
            key = job.block, job.arm, job.edit
            need(key not in self.proposals)
            ready[key] = rule
        self.proposals.update(ready)
        self.index += 1

    def release(self):
        need(self.index == 72 and len(self.proposals) == len(self.examples) == SLOTS)
        items = []
        for b in t.BLOCKS:
            for arm in POLICIES:
                pair = [self.proposals[b, arm, k] for k in (1, 2)]
                items.append(dict(block=b, arm=arm, edits=[r.export() if r else None for r in pair]))
        return dict(assignments=items, examples=self.examples)
