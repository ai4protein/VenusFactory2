"""Offline terminal decision generators for ordered bibliographic comparisons."""
from __future__ import annotations

from collections import Counter
import json

from .feedback_attribution import unique

ARMS = ("inherit", "reset", "inherit_state", "reset_state")
STEPS = (0, -1, 1, -2, 2)
INITIAL = {"seed": [50, 0], "direction": [0, 0], "regions": [], "window": 1}


def parse(raw):
    answer = json.loads(raw, object_pairs_hook=unique)
    if (type(answer) is not dict or set(answer) != {"hypothesis", "rationale", "falsifier", "program"}
            or any(type(s) is not str or not s.strip() for s in answer.values())):
        raise ValueError("Four strings required")
    p = json.loads(answer["program"], object_pairs_hook=unique)
    if (type(p) is not dict or set(p) != set(INITIAL) or type(p["window"]) is not int
            or p["window"] not in range(1, 5)):
        raise ValueError("Invalid generator fields")

    def vector(items, length):
        if (type(items) is not list or len(items) != length
                or any(type(x) is not int or abs(x) > 10000 for x in items)):
            raise ValueError("Invalid integer vector")

    vector(p["seed"], 2)
    vector(p["direction"], 2)
    if not 0 <= p["seed"][0] <= 100 or abs(p["direction"][0]) > 100:
        raise ValueError("Carry outside bounds")
    if type(p["regions"]) is not list or len(p["regions"]) > 4:
        raise ValueError("Up to four regions")
    for row in p["regions"]:
        vector(row, 6)
        if row[0] > row[1] or row[2] > row[3]:
            raise ValueError("Inverted region")
    if not any(p["direction"]) and not any(r[-1] for r in p["regions"]):
        raise ValueError("A proposal needs a search direction")
    return p


def rule(p, step, *, common=False):
    """A fixed start removes the seed and regional intercepts, retaining the search."""
    if step not in STEPS:
        raise ValueError("Unknown search position")
    carry, cut = INITIAL["seed"] if common else p["seed"]
    weight, offset = p["direction"]
    return dict(carry=min(100, max(0, carry+step*weight)), cut=cut+step*offset,
                regions=[[a, b, u, v, (0 if common else m)+step*d] for a, b, u, v, m, d in p["regions"]])


def keep(candidate, x, y):
    threshold = candidate["cut"]
    for a, b, u, v, delta in candidate["regions"]:
        if a <= x <= b and u <= y <= v:
            threshold += delta
    carry = candidate["carry"]
    return x > 0 and carry*x+(100-carry)*y > 100*threshold


def cost(candidate, samples):
    """Gate-independent terms cancel in each fit and every paired upgrade decision."""
    return sum(n*(max(0, z)-keep(candidate, x, y)*z)
               for (x, y, z), n in samples.items() if x > 0 and z)


def fit(p, past, *, common=False):
    if not past:
        return dict(step=0, scores=None, rule=rule(p, 0, common=common))
    samples = Counter()
    for block in past[-3*p["window"]:]:
        samples.update(block)
    candidates = [rule(p, j, common=common) for j in STEPS]
    scores = [cost(r, samples) for r in candidates]
    best = scores.index(min(scores))
    return dict(step=STEPS[best], scores=scores, rule=candidates[best])


def parent(path, arm):
    if arm not in ARMS:
        raise ValueError("Unknown condition")
    if not path:
        return INITIAL
    return path[0 if arm.startswith("reset") else -1]["retained"]


def advance(path, arm, candidate, error, past, fresh):
    """Select independent of the proposed mechanism's own approval rule."""
    if len(past) != 3*len(path) or len(fresh) != 3 or any(not s.total() for s in fresh):
        raise ValueError("Incomplete development window")
    if (candidate is None) != bool(error):
        raise ValueError("Ambiguous delivery")
    previous = parent(path, arm)
    incumbent = fit(previous, past)
    proposal = fit(candidate, past) if candidate is not None else None
    challenger = incumbent if proposal is None else proposal
    gains = [cost(incumbent["rule"], block)-cost(challenger["rule"], block) for block in fresh]
    if len({block.total() for block in fresh}) != 1:
        raise ValueError("Unmatched development sizes")
    if error:
        action = "failed"
    elif not path:
        action = "initialize"
    elif gains[0] <= 0:
        action = "reject"
    elif gains[0]+gains[1] <= 0:
        action = "rollback"
    else:
        action = "accept"
    accepted = action in ("initialize", "accept")
    trial = action in ("initialize", "accept", "rollback")
    applied = (incumbent, challenger if trial else incumbent, challenger if accepted else incumbent)
    cells = [[0]*7 for _ in range(3)]
    for model, block in zip(applied, fresh, strict=True):
        for (x, y, z), n in block.items():
            if x <= 0:
                continue
            use = keep(model["rule"], x, y)
            row = cells[1+(y > 0)-(y < 0)]
            for i, v in enumerate((1, x, y, z, int(use), max(0, -z)*use, max(0, z)*(not use))):
                row[i] += n*v
    return dict(before=previous, incumbent=incumbent, proposed=candidate, proposal=proposal,
                gains=gains, action=action, retained=candidate if accepted else previous,
                cells=cells, error=error)


def question(c, g, arm, path, past):
    if len(path) != g-1 or len(past) != 3*len(path):
        raise ValueError("Wrong generation")
    p = parent(path, arm)
    feedback = [] if arm.endswith("_state") else [
        {k: entry[k] for k in ("action", "cells", "gains")} for entry in path]
    state = dict(path=c, round=g, parent=p, current_step=fit(p, past)["step"], feedback=feedback)
    return """Scientist. Design a reusable terminal review mechanism for bibliographic choices.
Work only on the numerical summaries. No tools, code, article content or biomedical advice.
Signals x,y,z in [-10000,10000] are signed gains of a new rule on three separate blocks.
Trial admission is fixed: try only if x>0. After y choose whether to continue for z. Never
see z until after deciding. Minimize lost positive z when withdrawing and harm from negative
z when continuing. First-period cost is sunk. Seek transfer across unfamiliar topics.
A program has seed [carry,cut] and direction [dc,dt]. For integer step j, carry = clip(seed
carry+j*dc,0,100), threshold = cut+j*dt. Up to four regions [xmin,xmax,ymin,ymax,m,d] add
m+j*d to threshold whenever x and y are in their inclusive ranges. Overlapping additions sum.
Continue if carry*x+(100-carry)*y > 100*threshold. The program selects the first step minimizing
prior loss in order 0,-1,1,-2,2 over the most recent window rounds, or step zero without data.
The first proposal initializes the path. Later proposals compete against the current parent
on new batches A,B,C of review decisions. Try if saved cost on A>0, keep only if A+B>0.
C is observed later. If present, feedback lists round actions, three total savings and rows for
y<0, y=0, y>0. Each row sums [trials,x,y,z,continued,harm from continuing,missed positive z
after withdrawal] under the mechanisms actually used. An empty history is possible.
Return four nonempty strings: hypothesis, rationale, falsifier (each one short sentence),
program (a serialized JSON object). Format example:
{"seed":[50,0],"direction":[5,10],"regions":[[1,300,-10000,-1,20,10]],"window":2}
Use integers only, absolute value <=10000. Seed carry 0..100, dc -100..100, window 1..4.
At least one dc, dt or d must be nonzero. No markup. Be concise.
""" + json.dumps(state, sort_keys=True, separators=(",", ":"))
