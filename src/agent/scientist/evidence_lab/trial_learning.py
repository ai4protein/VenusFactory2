"""Offline trial learning for bibliographic comparisons. No live service changes."""
from __future__ import annotations

from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json

from . import feedback_attribution as rules

START = dict(gate=0, carry=50, cuts=[0]*9)
STEPS = (0, -1, 1, -2, 2)
ARMS = ("record", "shuffled", "state")
COSTS = ("reject_trial", "reject_final", "trial_harm", "false_accept", "false_rollback")


def parse(raw):
    """Strict data only. The returned strings never execute or enter later prompts."""
    obj = json.loads(raw, object_pairs_hook=rules.unique)
    if (type(obj) is not dict or set(obj) != {"hypothesis", "program", "falsifier", "rationale"}
            or any(type(v) is not str or not v.strip() for v in obj.values())):
        raise ValueError("Expected four strings")
    p = json.loads(obj["program"], object_pairs_hook=rules.unique)
    if type(p) is not dict or set(p) != {"seed", "axis", "window"}:
        raise ValueError("Expected a trial generator")
    rules.parse(json.dumps(dict(obj, program=json.dumps(p["seed"]))))
    if type(p["window"]) is not int or not 1 <= p["window"] <= 4:
        raise ValueError("Bad history window")
    axis = p["axis"]
    if (type(axis) is not list or len(axis) != 11
            or any(type(v) is not int or abs(v) > (100 if j == 1 else 10000)
                   for j, v in enumerate(axis)) or not any(axis)):
        raise ValueError("Bad direction")
    return p


def outcomes(rule, x, y, z):
    """B is charged before C. An initial rejection is irrevocable within a case."""
    early = x > rule["gate"]
    terminal = rules.act(rule, x, y)
    use = terminal == "accept"
    if use and not early:
        raise ValueError("Invalid continuation")
    return terminal, (
        0 if early else max(y, 0),
        0 if early else max(z, 0),
        max(-y, 0) if early else 0,
        max(-z, 0) if use else 0,
        max(z, 0) if early and not use else 0,
    )


def cost(rule, histogram):
    """Exact mean two-period loss in basis points, even for a failed trial."""
    return Fraction(sum(n*sum(outcomes(rule, *case)[1]) for case, n in histogram.items()),
                    2*sum(histogram.values()))


def propose(program, past):
    """The model specifies a direction in rule space and its own calibration window."""
    s = program["seed"]
    center = [s["gate"], s["carry"], *s["cuts"]]
    training = Counter()
    for panel in past[-3*program["window"]:]:
        training.update(panel)
    candidates, scores = [], []
    for step in STEPS:
        values = [x+step*d for x, d in zip(center, program["axis"], strict=True)]
        bounds = [max(-10001, min(10000, v)) for v in values]
        candidate = dict(gate=bounds[0], carry=min(100, max(0, bounds[1])), cuts=bounds[2:])
        candidates.append(candidate)
        scores.append(cost(candidate, training) if training else Fraction(0))
    k = scores.index(min(scores))
    search = dict(window=program["window"], step=STEPS[k], candidates=candidates,
                  costs_bp=[[x.numerator, x.denominator] for x in scores] if training else [])
    return candidates[k], search


def empirical(past):
    """Optimize an initial gate exactly for two fixed terminal rules on historical data."""
    training = Counter()
    for panel in past:
        training.update(panel)
    if not training:
        return START
    by_sign = [0]*9
    for (x, y, z), n in training.items():
        by_sign[rules.cell(x, y)] += z*n
    learned = [-10001 if v > 0 else 10000 if v < 0 else 0 for v in by_sign]
    size = sum(training.values())
    best, value = START, cost(START, training)
    for cuts in ([0]*9, learned):
        template = dict(gate=-10001, carry=50, cuts=cuts)
        # Difference between never first trying a candidate and trying it.
        change = Counter()
        for (x, y, z), n in training.items():
            change[x] += n*(y + (rules.act(template, x, y) == "accept")*z)
        total = cost(template, training)
        for threshold in (-10001, *sorted(change)):
            total += Fraction(change[threshold], 2*size)
            if total < value:
                value, best = total, dict(template, gate=threshold)
    return best


def evolve(parent, generator, error, past, fresh, *, control=False):
    """No current or future observation can influence search on past blocks."""
    if len(fresh) != 3 or len(past) % 3:
        raise ValueError("Broken calendar")
    row = dict(before=parent, after=parent, error=error, generator=generator, proposal=None)
    if error:
        return row
    if control:
        proposal = empirical(past)
    else:
        proposal, row["search"] = propose(generator, past)
    gains = [round(cost(parent, group)-cost(proposal, group)) for group in fresh]
    action, losses = outcomes(parent, *gains)
    applied = proposal if gains[0] > parent["gate"] else parent
    return dict(row, proposal=proposal, gains=gains, action=action,
                costs=list(losses), during=applied, after=proposal if action == "accept" else parent)


def shuffled(cases, label):
    """Rotate matched trial and final outcomes relative to initial signals."""
    if len(cases) < 2:
        return cases
    step = 1+int(sha256(label.encode()).hexdigest(), 16) % (len(cases)-1)
    return [(x, y, z) for (x, _, _), (_, y, z) in zip(cases, cases[step:]+cases[:step], strict=True)]


def memory(arm, c, path, observed):
    """Only past rounds. Counterfactual costs are recomputed under the original rule."""
    if len(observed) != 3*len(path) or arm not in ARMS:
        raise ValueError("Misaligned history")
    if arm == "state" or not path:
        return {}
    rows = [[0]*9 for _ in rules.CELLS]
    for b, panel in enumerate(observed):
        ruler = path[b//3]["before"]
        for index, cases in enumerate(panel):
            if arm == "shuffled":
                cases = shuffled(cases, f"trial|{c}|{b}|{index}")
            for x, y, z in cases:
                _, losses = outcomes(ruler, x, y, z)
                row = rows[rules.cell(x, y)]
                for i, v in enumerate((1, x, y, z, *losses)):
                    row[i] += v
    past = [r["gains"] for r in path if not r["error"]]
    if arm == "shuffled":
        past = shuffled(past, f"upgrades|{c}|{len(past)}")
    trail = []
    i = 0
    for row in path:
        if row["error"]:
            trail.append(dict(failed=True))
        else:
            action, loss = outcomes(row["before"], *past[i])
            trail.append(dict(generator=row["generator"], step=row["search"]["step"],
                              proposal=row["proposal"], xyz=past[i], action=action, costs=loss))
            i += 1
    return dict(cells=rows, upgrades=trail)


def prompt(c, g, parent, previous):
    return """Scientist, improve a two-stage rule for literature ranking changes and for admitting its own
replacement. No tools, article content, biomedical advice or code. Output only the requested data.
On fresh disjoint samples, x,y,z are gains of the proposed version over its parent in integer basis
points. Start a provisional trial for period B only if x>gate, otherwise keep the parent in B and C.
After paying B's outcome y, continue the candidate for C if (carry*x+(100-carry)*y)/100>cuts[cell],
else withdraw to the parent. Cell signs of (x,y) are --,-0,-+,0-,00,0+,+-,+0,++. Never see z before
choosing. Minimize average opportunity loss in B and C: lose a positive gain when declining or the
magnitude of a negative gain when using. Trial loss is charged even after withdrawal. Your incumbent
judges a proposed rule by this same process, using reductions in ranking decision loss as signals.
Design a generator: a seed rule, search axis and history window. Five candidates are seed+j*axis for
j=0,-1,1,-2,2. Clip gate and cuts to [-10001,10000] and carry to [0,100]. Select by smallest mean
two-period loss on the last window completed ranking rounds, first in ties, seed if no past data.
Costs are integers summed separately: missed B after rejection, missed C after rejection, B harm
during trial, C harm after continuing, missed C after withdrawal. When shown, past cells contain
[count,sum x,sum y,sum z, five cost sums] under the then-current rule, and upgrades summarize prior
rule proposals. Some history may be noisy. Preserve useful decisions and explore a falsifiable change.
Return four nonempty strings: hypothesis, rationale, falsifier (short English sentences), program.
Program is a serialized JSON object like {"seed":{"gate":0,"carry":50,"cuts":[0,0,0,0,0,0,0,0,0]},
"axis":[10,5,0,0,0,0,0,0,0,0,0],"window":2}. Integer axis offsets for gate, carry, nine cuts in
that order, each from -10000 to 10000 except carry from -100 to 100, not all zero. Integer window
1 through 4. Seed integers within clipping bounds. No markup.
""" + json.dumps(dict(chain=c, round=g, incumbent=parent, history=previous),
                 separators=(",", ":"), sort_keys=True)
