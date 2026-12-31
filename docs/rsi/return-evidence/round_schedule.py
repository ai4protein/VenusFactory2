"""Supply six globally selected cases, preserving the precommitted balanced schedule."""
from dataclasses import dataclass

from archive_client import HERE, need, pack, read, sha
from prior_pool import EARLIER
import edit_schedule as original
from edit_schedule import POLICIES, LIMIT, SLOTS, cases, t, payload, prompt
import full_wave as wave
import replay_wave as replay
import select_evidence as selection

TEXT = HERE / "writer.md"


@dataclass(frozen=True, slots=True)
class Task(original.Task):
    @property
    def key(self):
        return f"rev27-{self.block:02}-{self.arm}-{self.edit}"


def batches():
    for group in original.batches():
        yield tuple(Task(job.block, job.arm, job.edit) for job in group)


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
        self.wave = wave.LargeWave(self.fit, lessons["second"])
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
            candidates, _ = self.wave.pool(menu, writer)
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
        record = cases.receipt(selected)
        record["counts"] = selection.describe(cases.message(selected))
        return payload(job.edit, writer, menu, priors, self.fixed, selected), record


class Assignments(original.Assignments):
    def __init__(self, source):
        super().__init__(source)
        self.jobs = tuple(batches())
        need(len(self.jobs) == 72 and len({z.key for row in self.jobs for z in row}) == SLOTS)
