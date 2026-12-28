"""Full prequential and frozen evaluations with explicit, delayed data flow."""

from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import json
import sys

import oracle

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[2]/"src"
sys.path.insert(0, str(SRC))
try:
    from agent.scientist.evidence_lab.ranking_duel import (
        Learner, Pool, Rule, JOINT, Memory, EMPTY, PRIOR,
    )
finally:
    sys.path.pop(0)


LIVE = ("full", "cold", "generate", "approve", "unconditional", "no_return", "never", "always")
FROZEN = (*LIVE[:5], "constant", "no_return")
LOCAL = ("approve", "generate", "zero")
DIRECT = tuple("direct"+str(i) for i in range(7))
TASKS = ("calendar", "blocks")
DRUG = "66d4f474a35ab453030767acdc22dc1d88015f7dcdda5bd662be63318c32a388"
BLOCKS = "620294e5faa8fcd0e5a3f955ec514c08a7a0e3e8dbd7cfa0ba8ae3fa1eee1ffb"


def check(value):
    if not value:
        raise ValueError("Duel reconstruction failed")


def pack(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def hashed(data):
    return sha256(data).hexdigest()


def sources(task):
    check(task in TASKS)
    calendar = task == "calendar"
    path = "reading-edits/panel.json" if calendar else "selective-review/transfer.json"
    raw = (HERE.parent/path).read_bytes()
    check(hashed(raw) == (DRUG if calendar else BLOCKS))
    if calendar:
        groups = json.loads(raw)
        check([[len(s) for s in g] for g in groups] ==
              [[7]*8, [5]*8, [6]*2+[5]*6, [9]*8, [17]*8])
        return list(zip(*groups, strict=True))
    support = json.loads(raw)["support"]
    check(len(support) == 32 and all(len(s) == 10 for s in support))
    rows = [p for group in support for p in group]
    return [[rows[k+i:k+j] for i, j in ((0, 6), (6, 12), (12, 18), (18, 24), (24, 40))]
            for k in range(0, 320, 40)]


def split(pool):
    x = Pool(tuple(tuple(r[:6]) for r in pool))
    check(all(len(r) == 7 and type(r[6]) is int and r[6] in (0, 1) for r in pool))
    return x, tuple(r[6] for r in pool)


def alternate(m, key, task, stream):
    records = m.records
    if key == "rotate":
        return Memory(tuple(replace(p, outcome=records[i-1].outcome)
                            for i, p in enumerate(records)))
    if key == "drop_errors":
        return Memory(tuple(p for p in records if not p.mistake))
    if key == "drop_correct":
        return Memory(tuple(p for p in records if p.mistake or p.outcome == 0))
    check(key.startswith("del") and 0 <= int(key[3:]) < 32)
    discard = set()

    def order(i):
        return hashed(f"duel/{task}/{stream}/{key[3:]}/{i}".encode("ascii"))

    for action in "HAR":
        indices = [i for i, p in enumerate(records) if ("H" if p.held else p.move) == action]
        size = sum(records[i].mistake for i in indices)
        discard.update(sorted(indices, key=order)[:size])
    return Memory(tuple(p for i, p in enumerate(records) if i not in discard))


def describe(memory):
    return tuple((p.move, p.sign, p.count, p.prior_cue, p.contrast, p.outcome, p.mistake)
                 for p in memory.records)


def versions(state):
    return tuple(v.weights for v in state)


def compare(decision):
    # The independent program receives no labels from this pool.
    d = decision
    state = d.before
    out = oracle.step(d.pool.ranks, versions(state.stack), state.cue,
                      describe(state.memory), d.arm, d.allow)
    fields = dict(draft=d.draft.weights, choice=d.selected.action,
                  compare=d.best_move.action if d.best_move else None,
                  probe=d.probe, read=d.read,
                  runners={o.action:o.runner for o in d.options},
                  vote={o.action:o.vote for o in d.options}, after=versions(d.after))
    check(out == fields)


def log(d):
    compare(d)
    result = dict(choice=d.selected.action, applied=d.application, read=d.read,
                  probe=d.probe, draft=d.draft.weights, allow=d.allow,
                  compare=d.best_move.action if d.best_move else None,
                  eligible={o.action:o.runner for o in d.options},
                  vote={o.action:str(o.vote) for o in d.options})
    return result


def transition(d, bits, freeze):
    """Check labels, signs, version continuity and memory separately."""
    check(len(set(d.read)) == 2)
    obs = d.observe(bits, freeze=freeze)
    delta = tuple((a-b)*(bits[0]-bits[1]) for a, b in
                  zip(*(d.pool.ranks[i] for i in d.read), strict=True))
    check(delta == obs.learner.cue and obs.learner.stack == d.after)
    prior = describe(d.before.memory)
    if d.probe:
        diff = tuple(a-b for a, b in zip(d.pool.ranks[d.best_move.runner],
                                          d.pool.ranks[d.options[0].runner], strict=True))
        held = d.selected.action == "H"
        outcome = bits[int(held)] - bits[int(not held)]
        value = sum(b*x for b, x in zip(PRIOR, diff, strict=True))
        record = (d.best_move.action, (value > 0)-(value < 0), sum(x > 0 for x in diff),
                  d.before.cue, diff, outcome, bits[0] < bits[1])
        check(describe(Memory((obs.record,))) == (record,))
        if not freeze:
            prior += (record,)
    else:
        check(obs.record is None)
    check(describe(obs.learner.memory) == prior)
    return obs


def run(pools, learner, arm, *, freeze=False, matched=False):
    records = []
    for i, raw in enumerate(pools):
        x, labels = split(raw)
        allow = not freeze or (i % 2 == 0 and i+1 < len(pools))
        d = learner.decide(x, arm=arm, allow=allow)
        row = log(d)
        row.update(stack=versions(learner.stack), cue=learner.cue,
                   history=hashed(pack(describe(learner.memory))), offers={}, excluded={})
        for action, version in (("A", d.draft),
                                ("R", learner.stack[-2] if len(learner.stack) > 1 else None)):
            if version is None:
                row["excluded"][action] = "no predecessor"
                continue
            r = next(j for j in version.choose(x) if j != d.anchor)
            contrast = zip(x.ranks[r], x.ranks[d.options[0].runner], PRIOR, strict=True)
            row["offers"][action] = (r, sum((a-b)*w for a, b, w in contrast))
            if action not in row["eligible"]:
                row["excluded"][action] = ("disabled" if action == "R" and arm == "no_return"
                                            else "same H" if r == d.options[0].runner else "same R")
        if matched:
            check(arm == "full" and freeze)
            row["local"] = {name: log(
                replace(learner, cue=EMPTY).decide(x, allow=allow) if name == "zero"
                else learner.decide(x, arm=name, allow=allow)) for name in LOCAL}
        # No evaluation labels are passed to the learner outside the paid pair.
        bits = tuple(labels[j] for j in d.read)
        obs = transition(d, bits, freeze)
        learner = obs.learner
        row.update(labels=bits, paid=sum(bits), result=obs.record.outcome if d.probe else None,
                   after=versions(learner.stack), next_cue=learner.cue)
        records.append(row)
    # Score the full-label applications only after the run has closed.
    for row, raw in zip(records, pools, strict=True):
        for item in [row, *row.get("local", {}).values()]:
            item["app"] = sum(raw[j][6] for j in item["applied"])
    return records, learner


def fixed(pools, rule, anchor=False):
    rows = []
    for raw in pools:
        x, labels = split(raw)
        read = rule.choose(x)
        if anchor:
            top = JOINT.choose(x)[0]
            read = top, next(j for j in read if j != top)
        bits = tuple(labels[j] for j in read)
        rows.append(dict(paid=sum(bits), app=sum(bits), choice="D", probe=False, result=None,
                         read=read, applied=read, labels=bits))
    return rows


def train(data):
    runs = []
    for stream in data:
        traces = {}
        states = {}
        checkpoints = [Memory()]
        for name in LIVE:
            state = Learner()
            traces[name] = []
            for w in stream[:4]:
                trail, state = run(w, state, name)
                traces[name].extend(trail)
                if name == "full":
                    checkpoints.append(state.memory)
            states[name] = state
        runs.append((traces, states, checkpoints))
    return runs


def analyze(task, data, runs, stream):
    traces, states, checkpoints = runs[stream]
    last = data[stream][4]
    live = {name:run(last, state, name)[0] for name, state in states.items()}
    parents = [Rule(tuple(120*int(i == j) for i in range(6))) for j in range(6)]
    parents.append(Rule((20,)*6))
    baseline = {name:fixed(last, rule) for name, rule in zip(DIRECT, parents, strict=True)}
    live.update(baseline)
    challenge = {}
    for generation, memory in enumerate(checkpoints):
        tests = {name:run(last, Learner(memory=memory), name, freeze=True,
                          matched=name == "full")[0] for name in FROZEN}
        tests.update(baseline)
        tests["supervised"] = fixed(last, memory.draft(EMPTY), True)
        if generation == 4:
            for shift in range(1, 8):
                alt = runs[(stream+shift)%8][2][4]
                tests[f"shift{shift}"] = run(last, Learner(memory=alt), "full", freeze=True)[0]
            for key in ["rotate", "drop_errors", "drop_correct", *[f"del{i}" for i in range(32)]]:
                alt = alternate(memory, key, task, stream)
                tests[key] = run(last, Learner(memory=alt), "full", freeze=True)[0]
        challenge[str(generation)] = tests
    for reference in ("paid", "app", "applied", "choice", "probe", "read", "draft"):
        initial = challenge["0"]["full"]
        for g in range(5):
            check([r[reference] for r in initial] ==
                  [r[reference] for r in challenge[str(g)]["cold"]])
    return dict(training=traces.pop("full"), other_training=traces,
                checkpoints=list(map(describe, checkpoints)), live=live, challenge=challenge)
