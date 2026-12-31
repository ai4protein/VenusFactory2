"""Prospective schedule and single-arm feedback for numerical article indexing."""
from dataclasses import dataclass
from functools import lru_cache
import json

from decision_trace import p, need
from index_inputs import HERE, home, pack, read, sha
from shortlists import Marked, fit, prior
from wave_summary import ARMS, Example, base_summary, displace, report, unavailable

BLOCKS = 12
TURNS = 5
BATCH = 3
SLOTS = BLOCKS * (1 + len(ARMS) * (TURNS - 1))
LIMIT = 24_000
TEACHING = "bb907872880d37f9be0b11629c71053a5de9a2ae4e1aca5fd5a918e33fdbc964"
ROLES = ("fit", "wave1", "wave2", "wave3", "wave4")
PROMPT = HERE / "instructions.md"
SIDES = ("support", "target")


def sources():
    locked = json.loads(read(HERE / "teaching_labels.lock", TEACHING))
    version = json.loads(read(HERE / "features.lock", locked["features"]))
    for row in (locked["files"], version["inputs"]):
        for name, expected in row.items():
            read(HERE / name, expected)
    place = home()
    features = json.loads(read(place / "word_shapes_teaching.json", version["panels"]["teaching"]))
    groups = json.loads(read(place / "word_shapes_groups.json", version["panels"]["groups"]))
    labels = json.loads(read(place / "teaching_labels.json", locked["labels"]))
    assigned = {str(j): row[0] for j, row in enumerate(groups) if row[0] in ROLES}
    need(len(groups) == 301 and len(assigned) == 75 and assigned.keys() == labels.keys() == features.keys())
    waves = {tag: [] for tag in ROLES}
    for pos, role in assigned.items():
        need(set(features[pos]) == set(labels[pos]) == set(SIDES))
        rows = [Marked.load(features[pos][k], labels[pos][k]) for k in SIDES]
        waves[role].append(Example(*rows))
    need(all(len(x) == 15 for x in waves.values()))
    fitting = tuple(t for x in waves["fit"] for t in (x.support, x.target))
    return fitting, tuple(tuple(waves[k]) for k in ROLES[1:])


@dataclass(frozen=True, slots=True)
class Job:
    block: int
    arm: str
    generation: int

    def __post_init__(self):
        need(type(self.block) is int and 0 <= self.block < BLOCKS)
        need(type(self.generation) is int and 1 <= self.generation <= TURNS)
        need(type(self.arm) is str and self.arm in (("shared",) if self.generation == 1 else ARMS))

    @property
    def key(self):
        return f"index25-{self.block:02}-{self.arm}-{self.generation}"


def batches():
    for j in range(0, BLOCKS, BATCH):
        yield tuple(Job(k, "shared", 1) for k in range(j, j + BATCH))
    for g in range(2, TURNS + 1):
        for j in range(BLOCKS):
            block = (j + 5 * (g - 2)) % BLOCKS
            yield tuple(Job(block, ARMS[(k + block + g) % BATCH], g) for k in range(BATCH))


def submitted(seq):
    return [None if z is None else z.export() for z in seq]


def prompt(job, baseline, drafts, history):
    need(type(job) is Job and job.generation == 1 + len(drafts) == 1 + len(history))
    for j, row in enumerate(history):
        need(set(row) == set(unavailable()))
        if job.arm == "withheld":
            need(row == unavailable())
        else:
            need(job.arm in ARMS and len(row["offers"]) == j + 2)
    data = dict(block=job.block, revision=job.generation, fixed=baseline,
                starting=p.INITIAL.export(), drafts=submitted(drafts), reports=history)
    text = read(PROMPT).decode("ascii").rstrip() + "\n" + pack(data).decode("ascii")
    need(text.isascii() and len(text.encode()) <= LIMIT, "oversize teaching summary")
    return text


def decode(rule):
    if rule is None:
        return None
    obj = p.Rule.parse(rule)
    need(obj.export() == rule, "non-canonical answer")
    return obj


class Schedule:
    def __init__(self, fitting, waves, controls=None):
        need(len(waves) == TURNS - 1 and all(len(row) == 15 for row in waves))
        self.waves = waves
        self.displaced = tuple(displace(v) for v in waves)
        self.controls = controls or (fit(fitting, False), fit(fitting, True))
        self.baseline = base_summary(fitting, self.controls)
        self.estimate = lru_cache(maxsize=SLOTS + 1)(lambda code: prior(code, fitting))
        self.jobs = tuple(batches())
        self.index = 0
        self.actions = {(k, name): [] for k in range(BLOCKS) for name in ARMS}
        self.notes = {k: [] for k in self.actions}
        self.audit = {}

    def next(self):
        need(self.index < len(self.jobs))
        data = []
        for job in self.jobs[self.index]:
            key = (job.block, job.arm)
            text = prompt(job, self.baseline, self.actions.get(key, []), self.notes.get(key, []))
            data.append((job, text))
        return data

    def summarize(self, history, arm):
        if arm == "withheld":
            return unavailable()
        need(arm in ARMS)
        row = (self.displaced if arm == "displaced" else self.waves)[len(history) - 1]
        lineage = (p.INITIAL, *history)
        priors = tuple(None if z is None else self.estimate(z.rank) for z in lineage)
        return report(lineage, priors, row)

    def accept(self, responses):
        need(len(responses) == BATCH)
        actions = []
        for (job, text), value in zip(self.next(), responses, strict=True):
            need(job.key == value["case"] and job.key not in self.audit)
            need(sha(text.encode()) == value["request"])
            need(value["status"] in ("valid", "failed_delivery", "invalid_expression"))
            rule = decode(value["rule"])
            need((rule is not None) == (value["status"] == "valid"))
            actions.append((job, rule))
        changes = []
        for job, rule in actions:
            for arm in ARMS if job.arm == "shared" else (job.arm,):
                key = (job.block, arm)
                fresh = [*self.actions[key], rule]
                need(len(fresh) == job.generation)
                note = self.summarize(fresh, arm) if job.generation < TURNS else None
                changes.append((job, key, fresh, note))
        for job, key, fresh, note in changes:
            self.actions[key] = fresh
            records = self.audit.setdefault(job.key, {})
            if note is not None:
                self.notes[key].append(note)
                records[key[1]] = sha(pack(note))
        self.index += 1

    def result(self):
        need(self.index == len(self.jobs) == SLOTS // BATCH and len(self.audit) == SLOTS)
        need(all(len(v) == TURNS for v in self.actions.values()))
        need(all(len(v) == TURNS - 1 for v in self.notes.values()))
        runs = [dict(block=i, arm=name, offers=submitted(seq))
                for (i, name), seq in self.actions.items()]
        return dict(series=runs, summary_hashes=self.audit, fit_hash=sha(pack(self.baseline)),
                    control_hashes=[sha(pack(x.weights)) for x in self.controls])
