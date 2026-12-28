"""Explicitly separate policy calls from the table of observed outcomes."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
from random import Random
import sys

HERE = Path(__file__).resolve().parent
LIB = HERE.parents[2]/"src"
sys.path.insert(0, str(LIB))
from agent.scientist.evidence_lab.active_screening import (
    BASE, COLUMNS, Pool, Program, Rule, Session, Versions, decide, propose, tickets,
)
sys.path.pop(0)
import design_check

G0 = Program(BASE)
PANEL = "66d4f474a35ab453030767acdc22dc1d88015f7dcdda5bd662be63318c32a388"
ARMS = ("linked", "shuffled", "blind")


def need(check):
    if not check:
        raise ValueError("Selective study invariant failed")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pack(data):
    return json.dumps(data, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()


def save(name, obj):
    value = pack(obj)
    with name.open("xb") as f:
        f.write(value)
    return sha(value)


def get(path, pin):
    raw = path.read_bytes()
    need(sha(raw) == pin)
    return json.loads(raw)


def matrices(rows):
    result = []
    for pool in rows:
        need(type(pool) is list and all(type(row) is list and len(row)==7 for row in pool))
        result.append(Pool(tuple(tuple(row[:6]) for row in pool)))
    return result


def history():
    panel = get(HERE.parent/"reading-edits"/"panel.json", PANEL)
    need(len(panel) == 5)
    waves = panel[:4]
    for wave in waves:
        need(len(wave) == 8)
        for stream in wave:
            need(len(stream) >= 4)
            matrices(stream)
            need(all(type(x[6]) is int and x[6] in (0,1) for group in stream for x in group))
    return waves


def acquire(program, state, rows, split, seed, *, sampler=None, shuffle=None, verify=False):
    """Send only ranks before selection and two outcomes after each draw."""
    work = Session(program, state, proposals=split, checks=len(rows)-split,
                   seed=seed, sampler=sampler)
    rng = None if shuffle is None else Random(shuffle)
    flipped = 0
    for row, matrix in zip(rows, matrices(rows), strict=True):
        request = work.request(matrix)
        if verify:
            need(request.pi == design_check.probabilities(request.weights))
            need(request.pair == design_check.sample(request.weights, request.seed))
        labels = tuple(row[i][6] for i in request.pair)
        if rng is not None and rng.randrange(2):
            flipped += labels[0] != labels[1]
            labels = labels[::-1]
        work.observe(request, labels)
    new, stats = work.finish()
    return work, new, stats, flipped


def replay(program, state, readings, split, *, gate=None):
    first, second = readings[:split], readings[split:]
    candidate = propose(program, state, first)[0]
    new, scores = decide(gate or program, state, candidate, first, second)
    return new, candidate, scores


def compact(value):
    if isinstance(value, Fraction):
        return round(float(value), 5)
    if isinstance(value, dict):
        return {k:compact(v) for k,v in value.items()}
    if isinstance(value, list):
        return [compact(x) for x in value]
    return value


def summary(session, new, scores):
    rows = session.readings
    first = tuple(row for row in rows if row.request.phase == "proposal")
    offer, signals = propose(session.program, session.state, first)
    need(offer == session.candidate)
    delayed = [signals[0][k] for k in ("e","f","w")]
    # Do not disclose pool numbers, article numbers, raw text or unread labels.
    return compact([list(session.state.active.weights), [x["x"] for x in signals],
                    [x["l"] for x in signals], delayed, list(offer.weights),
                    [[s[k] for k in ("g","c","m","v","allowed")] for s in scores],
                    new.last[0], sum(sum(row.labels) for row in rows), len(rows)])


def trace(session):
    return [dict(seed=r.request.seed, pair=r.request.pair, bits=r.labels,
                 weights=r.request.weights, phase=r.request.phase) for r in session.readings]
