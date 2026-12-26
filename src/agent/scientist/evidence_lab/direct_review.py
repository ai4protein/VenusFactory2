"""Self-selection and audit of bibliographic ranking changes. Numerical sandbox only."""
from __future__ import annotations

from collections import Counter
from fractions import Fraction
import json

from .feedback_attribution import unique

ARMS = ("learn", "reset", "fixed", "state")
STEPS = (0, -1, 1, -2, 2)
OUTER = [0, 50, 0]
START = [0, 0, 0, 50, 0, 0, 0]
INITIAL = dict(seed=START, axis=[0]*7, judge=OUTER)
LIMITS = [(0, 1200), (-3000, 3000), (-3000, 3000), (0, 100), (0, 1200), (-3000, 3000), (-3000, 3000)]
N = 8*144


def parse(raw):
    record = json.loads(raw, object_pairs_hook=unique)
    if (type(record) is not dict or set(record) != {"hypothesis", "rationale", "falsifier", "program"}
            or not all(type(v) is str and v.strip() for v in record.values())):
        raise ValueError("Expected four strings")
    p = json.loads(record["program"], object_pairs_hook=unique)
    if type(p) is not dict or set(p) != set(INITIAL):
        raise ValueError("Malformed proposal")
    for name, bounds in (("seed", LIMITS), ("axis", [(-1200, 1200)]*7),
                         ("judge", [(-100, 100), (0, 100), (-100, 100)])):
        values = p[name]
        if (type(values) is not list or len(values) != len(bounds)
                or any(type(v) is not int or not low <= v <= high
                       for v, (low, high) in zip(values, bounds, strict=True))):
            raise ValueError("Bound violation")
    if not any(p["axis"]):
        raise ValueError("Missing search direction")
    return p


def position(p, j, common=False):
    if type(j) is not int or j not in STEPS:
        raise ValueError("Unknown step")
    base = START if common else p["seed"]
    return [max(a, min(b, v+j*d)) for v, d, (a, b) in zip(base, p["axis"], LIMITS, strict=True)]


def act(rule, h, x, y):
    px, gate, gx, carry, pr, cut, gy = rule
    trial = 100*x+px*h > 100*(gate+gx*(h*x < 0))
    keep = trial and carry*x+(100-carry)*y+pr*h > 100*(cut+gy*(h*y < 0))
    return trial, keep


def costs(x, y, z, b, c):
    if c and not b:
        raise ValueError("Cannot continue a refused trial")
    return (int(not b)*max(0, y), int(not b)*max(0, z), b*max(0, -y),
            c*max(0, -z), (b-c)*max(0, z))


def loss(rule, sample):
    total = 0
    for (h, x, y, z), n in sample.items():
        b, c = act(rule, h, x, y)
        total += n*(max(y, 0)+max(z, 0)-b*y-c*z)
    return total


def fit(p, calibration, *, common=False):
    if not calibration:
        return dict(step=0, scores=None, rule=position(p, 0, common))
    choices = [position(p, j, common) for j in STEPS]
    scores = [loss(r, calibration) for r in choices]
    best = scores.index(min(scores))
    return dict(step=STEPS[best], scores=scores, rule=choices[best])


def parent(path, arm):
    if arm not in ARMS:
        raise ValueError("Unknown condition")
    if not path:
        return INITIAL
    return path[0 if arm == "reset" else -1]["retained"]


def verdict(judge, a, b):
    gate, carry, cut = judge
    if a <= gate:
        return "reject"
    return "accept" if carry*a+(100-carry)*b > 100*cut else "rollback"


def summarize(rules, blocks):
    # Stratify by agreement with the historical estimate and first-period ties.
    rows = [[0]*9 for _ in range(4)]
    for rule, sample in zip(rules, blocks, strict=True):
        for (h, x, y, z), n in sample.items():
            b, c = act(rule, h, x, y)
            k = (0 if h < 0 else 1) if x == 0 else (2 if h*x < 0 else 3)
            vector = (1, b, c, *costs(x, y, z, b, c), (b-c)*max(0, -z))
            for i, amount in enumerate(vector):
                rows[k][i] += n*amount
    return rows


def last_batch(past):
    if len(past) % 3 or any(v.total() != N for v in past):
        raise ValueError("Partial prior round")
    samples = Counter()
    for sample in past[-3:]:
        samples.update(sample)
    return samples


def advance(path, arm, candidate, error, past, fresh):
    if (len(past) != 3*len(path) or len(fresh) != 3 or any(s.total() != N for s in fresh)
            or (candidate is None) != bool(error)):
        raise ValueError("Incomplete episode or ambiguous delivery")
    reference = parent(path, arm)
    history = last_batch(past)
    old = fit(reference, history)
    proposed = fit(candidate, history) if candidate is not None else None
    challenger = proposed or old
    deltas = [loss(old["rule"], block)-loss(challenger["rule"], block) for block in fresh]
    gains = [round(Fraction(number, 2*N)) for number in deltas]
    if error:
        action = "failed"
    elif not path:
        action = "initialize"
    else:
        action = verdict(reference["judge"], gains[0], gains[1])
    approved = action in ("initialize", "accept")
    trial = approved or action == "rollback"
    retained = candidate if approved else reference
    if arm == "fixed":
        retained = dict(retained, judge=OUTER)
    applied = [old["rule"], challenger["rule"] if trial else old["rule"],
               challenger["rule"] if approved else old["rule"]]
    cells = summarize(applied, fresh)
    return dict(before=reference, proposed=candidate, incumbent=old, proposal=proposed,
                deltas=deltas, gains=gains, action=action, retained=retained, cells=cells, error=error)


def question(c, g, arm, path, past):
    if not 1 <= g <= 5 or len(path) != g-1 or len(past) != 3*len(path):
        raise ValueError("Unaligned history")
    before = parent(path, arm)
    feedback = [] if arm == "state" else [
        {k: e[k] for k in ("action", "gains", "cells")} for e in path]
    state = dict(path=c, generation=g, parent=before,
                 last_fit=fit(before, last_batch(past))["rule"], feedback=feedback)
    return """Scientist. Propose a reusable rule for bibliographic ranking and for judging upgrades to
that rule. Use ONLY numerical evidence. No tools, code, article text or biomedical advice.
One comparison is a possible switch from ranking method A to B. h is B minus A's average
top-ten credit on independent historical references. x,y,z are observed credit differences
in three consecutive pools. Units are signed basis points. x,y,z are multiples of 1000.
Before seeing y decide on a trial, which earns y. After observing y decide on continuation,
which earns z. A refusal earns zero twice. Maximize total earnings against unfamiliar groups.
A program has integer lists seed, axis (7 entries each), judge (3 entries).
At step j the rule equals seed+j*axis clipped coordinatewise to seed limits.
Seed [px,gate,gx,carry,pr,cut,gy] takes px and pr in [0,1200], carry in [0,100],
other four in [-3000,3000]. Each axis entry in [-1200,1200], at least one nonzero.
Try if 100*x+px*h > 100*(gate+gx*I(h*x<0)). Only if tried, continue if
carry*x+(100-carry)*y+pr*h > 100*(cut+gy*I(h*y<0)). I is 1 if true, else 0.
Choose first best step among 0,-1,1,-2,2 on the last complete round, else 0.
Your proposal is compared to the current parent on new batches A,B,C. Gains are rounded
mean basis points saved per period versus the parent. The PARENT judge [t,w,u] tries a
change in B if A>t then retains it for C if w*A+(100-w)*B>100*u. t,u integers in
[-100,100], w in [0,100]. First proposal initializes. Propose your own judge to use on
future changes if retained. Some comparisons hold the judge fixed or restart the parent.
If provided, each past record gives action, [A,B,C] gains including rejected alternatives,
and four rows of costs for the ranking rules actually used across the three batches:
x=0 and h<0, x=0 and h>=0, x!=0 and h*x<0, remaining cases. Columns sum [opportunities,
tried,continued,lost positive y after refusal,lost positive z after refusal,harm from y,
harm continuing into negative z,positive z lost by withdrawing,negative z avoided by withdrawing].
Look for recurring errors at both levels. C cannot affect its own decision.
Return four nonempty strings hypothesis, rationale, falsifier (one short sentence each)
and program (a serialized JSON object). Format example:
{"seed":[100,0,0,50,50,0,0],"axis":[25,0,0,0,25,0,0],"judge":[0,50,0]}
No markdown.
""" + json.dumps(state, separators=(",", ":"), sort_keys=True)
