"""A bounded, data-only learner for paired bibliographic ranking decisions."""
from __future__ import annotations

from collections import Counter, defaultdict
import json

from .feedback_attribution import unique


ACTIONS = ("reject", "accept", "rollback")
LIMITS = ((0, 127), (25, 2000), (1000, 6000), (1, 256), (0, 1000), (0, 1))
INITIAL = {action: None for action in ACTIONS}
FIELDS = {"hypothesis", "rationale", "falsifier", "program"}


def parse(raw):
    """The model chooses parameters only. It cannot supply executable functions."""
    output = json.loads(raw, object_pairs_hook=unique)
    if type(output) is not dict or set(output) != FIELDS or not all(
            type(v) is str and v.strip() for v in output.values()):
        raise ValueError("Invalid response")
    program = json.loads(output["program"], object_pairs_hook=unique)
    if type(program) is not dict or set(program) != set(ACTIONS):
        raise ValueError("Three decision tables required")
    for arm in ACTIONS:
        spec = program[arm]
        if type(spec) is not list or len(spec) != len(LIMITS) or any(
                type(n) is not int or n < low or n > high
                for n, (low, high) in zip(spec, LIMITS, strict=True)):
            raise ValueError("Decision parameters out of range")
        if arm == "reject" and spec[0] > 15:
            raise ValueError("A refusal cannot observe the trial")
    return program


def action(x, y):
    if x <= 0:
        return "reject"
    return "accept" if x+y > 0 else "rollback"


def gains(sample):
    """Gain from changing exactly the indicated branch of the initial rule."""
    feedback = {k: [] for k in ACTIONS}
    for h, x, y, z in sample:
        k = action(x, y)
        if k == "reject":
            feedback[k].append((h, x, 0, y+z*(x+y > 0)))
        else:
            feedback[k].append((h, x, y, -z if k == "accept" else z))
    return feedback


def sign(x):
    return (x > 0) - (x < 0)


def code(spec, h, x, y):
    _, a, b, *_ = spec
    return (sign(h), min(5, abs(h)//a), sign(x), min(5, abs(x)//b),
            sign(y), min(5, abs(y)//b), sign(x+y))


def masks(spec):
    bits = spec[0]
    while True:
        yield tuple(i for i in range(7) if bits & (1 << i))
        if not bits or not spec[5]:
            break
        bits ^= 1 << (bits.bit_length()-1)


def fit_one(spec, examples):
    if spec is None:
        return ()
    levels = [(indices, defaultdict(lambda: [0, 0])) for indices in masks(spec)]
    for h, x, y, value in examples:
        values = code(spec, h, x, y)
        for indices, cells in levels:
            row = cells[tuple(values[i] for i in indices)]
            row[0] += 1
            row[1] += value
    return tuple((ix, {key: total > n*spec[4] for key,(n,total) in cells.items()
                       if n >= spec[3]}) for ix,cells in levels)


def fit(program, feedback):
    return {k: (program[k], fit_one(program[k], feedback[k])) for k in ACTIONS}


def flip(fitted, h, x, y):
    spec, levels = fitted
    if not levels:
        return False
    values = code(spec, h, x, y)
    for indices, cells in levels:
        key = tuple(values[i] for i in indices)
        if key in cells:
            return cells[key]
    return False


def decide(table, h, x, y):
    """The trial gate only observes h and x. Review additionally observes y."""
    if x <= 0:
        b = flip(table["reject"], h, x, 0)
        return b, b and x+y > 0
    k = action(x, y)
    return True, (k == "accept") != flip(table[k], h, x, y)


def costs(b, c, y, z):
    if c and not b:
        raise ValueError("Ineligible continuation")
    return max(y,0)+max(z,0)-b*y-c*z


def assess(table, sample):
    """Six statistics per initial action, with all costs measured in basis points."""
    total = 0
    rows = {k: [0]*6 for k in ACTIONS}
    for (h,x,y,z), n in Counter(sample).items():
        b, c = decide(table, h,x,y)
        k = action(x,y)
        current = costs(b,c,y,z)
        reference = costs(x>0, x>0 and x+y>0, y,z)
        delta = reference-current
        row = rows[k]
        values = (1, int((b,c)!=(x>0, x>0 and x+y>0)), delta>0, delta<0,
                  max(0,delta), max(0,-delta))
        for i,v in enumerate(values):
            row[i] += n*v
        total += n*current
    return dict(loss=total, branches=rows)


def step(parent, proposal, error, feedback, blocks, g):
    """Evaluate an update procedure on fresh opportunities before inheriting it."""
    if len(blocks) != 3 or g not in range(1,6) or (proposal is None) != bool(error):
        raise ValueError("Invalid round")
    before, candidate = fit(parent, feedback), fit(proposal or parent, feedback)
    old, trial, savings = [], [], []
    def observe(batch):
        old.append(assess(before, batch))
        trial.append(assess(candidate, batch))
        savings.append(old[-1]["loss"]-trial[-1]["loss"])
    observe(blocks[0])
    admitted = not error and (g == 1 or savings[0] > 0)
    observe(blocks[1])
    if error:
        status = "failed"
    elif g == 1:
        status = "initialize"
    elif not admitted:
        status = "reject"
    elif savings[0]+savings[1] > 0:
        status = "accept"
    else:
        status = "rollback"
    retained = proposal if status in ("initialize", "accept") else parent
    observe(blocks[2])
    return dict(before=parent, proposal=proposal, error=error, action=status,
                retained=retained, old=old, trial=trial, savings=savings)


def prompt(path, g, history):
    if not 1 <= path <= 12 or not 1 <= g <= 5 or len(history)!=g-1:
        raise ValueError("Invalid path or generation")
    parent = history[-1]["retained"] if history else INITIAL
    summaries = []
    for event in history:
        totals = {}
        for k in ACTIONS:
            totals[k] = [sum(v["branches"][k][i] for v in event["trial"]) for i in range(6)]
        summaries.append([event["proposal"], event["action"],event["savings"],totals])
    context = dict(path=path, generation=g, parent=parent, previous=summaries)
    return """Scientist. Design a compact learning algorithm for bibliographic ranking changes.
Numerical evidence only. No tools, code, article text or biomedical claims.
In each case h is historical mean credit advantage of the challenger. x,y,z are credit
differences on successive pools, signed basis points in multiples of 1000. Initially
reject at x<=0, else try and accept if x+y>0, else roll back. Trial earns y, keeping
earns z. A new corpus supplies independent examples of the initial rule's mistakes.
Learn from them by grouping similar past cases. For each initial action estimate the
mean net benefit of changing that action. For reject, switch to a trial with usual
review (benefit y+z*I[x+y>0]). For accept switch to rollback (-z), for rollback to
accept (z). Each new case can change only its initial branch.
Choose [mask,H,X,n,t,backoff] for EACH action. Mask sums bits defining cell matches:
1 sign(h), 2 min(5,abs(h)//H), 4 sign(x), 8 min(5,abs(x)//X),
16 sign(y), 32 min(5,abs(y)//X), 64 sign(x+y). Zero mask pools the entire action.
Mask 0..15 for reject (no y), 0..127 otherwise. H 25..2000, X 1000..6000.
At least n=1..256 examples and mean benefit strictly above t=0..1000 trigger change.
If n is unmet, backoff 1 removes highest bit repeatedly until supported, 0 keeps
initial action. All parameters integers. Aim for robust net savings on new material.
G1 initializes. Later keep a proposal if savings against the retained learner are
positive on A and A+B combined. C is later feedback. Previous rows are proposal,
status, three raw savings, then per-action [cases,flips,beneficial,harmful,sum saved,
sum lost] of that proposal against the initial rule. Failed delivery uses parent.
Give brief hypothesis, rationale and falsifier (one sentence each), and program as
a JSON string encoding just these keys, e.g.
{"reject":[1,100,1000,10,0,0],"accept":[17,150,1000,20,50,1],"rollback":[1,100,1000,10,0,0]}
Do not output extra text.
""" + json.dumps(context, separators=(",",":"), sort_keys=True)
