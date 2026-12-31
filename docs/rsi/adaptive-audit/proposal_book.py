"""One shared first draft per block, then three arms through the fifth revision."""
from dataclasses import dataclass

import teaching as t
from rank_data import ROOT, digest, need, pack, p

BLOCKS = 12
TURNS = 5
ARMS = t.ARMS
PROMPT = ROOT / "instructions.txt"
TIMEOUT = 1200
INPUT_CAP = 24_000
OUTPUT_CAP = 8_000
SLOTS = BLOCKS * (1 + (TURNS-1)*len(ARMS))


@dataclass(frozen=True, slots=True)
class Job:
    block: int
    arm: str
    generation: int

    def __post_init__(self):
        need(type(self.block) is int and 0 <= self.block < BLOCKS)
        need(type(self.generation) is int and 1 <= self.generation <= TURNS)
        need(self.arm in (("shared",) if self.generation == 1 else ARMS))

    @property
    def key(self):
        return f"audit22-{self.block:02}-{self.arm}-{self.generation}"


def batches():
    """Contemporaneous arms, rotated submission order, staggered block order by generation."""
    for start in range(0, BLOCKS, 3):
        yield tuple(Job(i, "shared", 1) for i in range(start, start+3))
    for g in range(2, TURNS+1):
        for k in range(BLOCKS):
            i = (k + 5*(g-2)) % BLOCKS
            yield tuple(Job(i, ARMS[(j+i+g) % len(ARMS)], g) for j in range(3))


def decode(value):
    return p.Rule.parse(value).export()


def make(job, initial, previous, reports):
    need(type(job) is Job and len(previous) == len(reports) == job.generation-1)
    for obj in previous:
        need(obj is None or decode(obj) == obj)
    for i, packet in enumerate(reports, 1):
        if job.arm == "withheld":
            need(packet == {})
        else:
            need(job.arm in ARMS and packet["wave"] == i)
    body = dict(tag=job.block, revision=job.generation, fixed=initial,
                starting=p.INITIAL.export(), drafts=previous, reports=reports)
    prompt = PROMPT.read_text(encoding="ascii").rstrip()+"\n"+pack(body).decode("ascii")
    need(prompt.isascii() and len(prompt.encode()) <= INPUT_CAP)
    return prompt


class Book:
    """Append in full batches. Nothing can inspect a subsequent teaching report."""

    def __init__(self, reference, waves):
        need(len(waves) == TURNS-1)
        self.reference = reference
        self.waves = waves
        self.index = 0
        self.order = tuple(batches())
        need(len(self.order) == SLOTS//3)
        self.histories = {(i, arm): [] for i in range(BLOCKS) for arm in ARMS}
        self.reports = {k: [] for k in self.histories}
        self.traces = {}

    def next(self):
        need(self.index < len(self.order))
        rows = []
        for job in self.order[self.index]:
            key = (job.block, job.arm)
            values = self.histories.get(key, [])
            need(len(values) == job.generation-1)
            submissions = [v.export() if v is not None else None for v in values]
            reports = [r.packet for r in self.reports.get(key, [])]
            text = make(job, self.reference.export(), submissions, reports)
            rows.append((job, text))
        return rows

    def advance(self, outcomes):
        targets = self.next()
        need(len(outcomes) == len(targets) == 3)
        parsed = []
        for (job, prompt), response in zip(targets, outcomes, strict=True):
            need(response["case"] == job.key and job.key not in self.traces)
            need(response["request"] == digest(prompt.encode()))
            need(response["status"] in ("valid", "failed_delivery", "invalid_expression"))
            obj = response["rule"]
            need((obj is not None) == (response["status"] == "valid"))
            if obj is not None:
                need(decode(obj) == obj)
            parsed.append((job, p.Rule.parse(obj) if obj is not None else None))
        for job, rule in parsed:
            after = {}
            for arm in ARMS if job.arm == "shared" else (job.arm,):
                pair = (job.block, arm)
                history = self.histories[pair]
                need(len(history) == job.generation-1)
                history.append(rule)
                if job.generation < TURNS:
                    wave = self.waves[job.generation-1]
                    report = wave.report(arm, history)
                    self.reports[pair].append(report)
                    after[arm] = report.audit
            self.traces[job.key] = after
        self.index += 1

    def summary(self):
        need(self.index == len(self.order) and len(self.traces) == SLOTS)
        need(all(len(v) == TURNS-1 for v in self.reports.values()))
        need(all(len(v) == TURNS for v in self.histories.values()))
        rows = []
        for (block, arm), values in sorted(self.histories.items()):
            sequence = [v.export() if v is not None else None for v in values]
            rows.append(dict(block=block, arm=arm, offers=sequence))
        return dict(series=rows, feedback=self.traces, fixed=self.reference.export())
