"""Offline inheritance of bibliographic decision generators, with time-specific feedback."""
from __future__ import annotations

import json

from . import trial_learning as trial

ARMS = ("active", "frozen", "state")
GENERATIONS = range(1, 6)


def stages(event):
    """Actual applied rules for pretrial, trial and post-audit ranking decisions."""
    return (event["before"], event.get("during", event["before"]), event["after"])


def inherited(path, past):
    if len(past) != 3*len(path):
        raise ValueError("Generator calibrated on unexpected blocks")
    generator = path[-1]["retained"] if path else None
    if generator is None:
        return None, trial.START, None
    rule, search = trial.propose(generator, past)
    return generator, rule, search


def advance(path, candidate, error, past, fresh, *, empirical=False):
    """Recalibrate the inherited search and propose a competing search with the same information."""
    generator, parent, fitting = inherited(path, past)
    if empirical:
        parent = path[-1]["after"] if path else trial.START
    transition = trial.evolve(parent, candidate, error, past, fresh, control=empirical)
    retained = candidate if transition.get("action") == "accept" else generator
    return dict(transition, inherited=generator, calibration=fitting, retained=retained)


def costs(arm, path, past):
    """Only the assignment of the ranking cost sums differs in the two record arms."""
    if arm not in ARMS or len(past) != 3*len(path):
        raise ValueError("Unaligned exposure")
    if arm == "state" or not path:
        return {}
    rows = [[0]*9 for _ in trial.rules.CELLS]
    upgrades = []
    for i, event in enumerate(path):
        for j, rule in enumerate(stages(event)):
            if arm == "frozen":
                rule = event["before"]
            for (x, y, z), n in past[3*i+j].items():
                _, v = trial.outcomes(rule, x, y, z)
                bucket = rows[trial.rules.cell(x, y)]
                for h, value in enumerate((1, x, y, z, *v)):
                    bucket[h] += n*value
        if event["error"]:
            upgrades.append({"failed": True})
        else:
            upgrades.append({k: event[k] for k in ("before", "generator", "proposal", "gains",
                                                     "action", "costs")})
    return dict(cells=rows, upgrades=upgrades)


def question(chain, g, arm, path, past):
    if len(path) != g-1 or g not in GENERATIONS:
        raise ValueError("Unexpected round")
    generator, parent, _ = inherited(path, past)
    context = dict(chain=chain, round=g, current_search=generator, incumbent=parent,
                   history=costs(arm, path, past))
    return """Scientist, propose a reusable generator for decisions on ranking scientific literature.
No tools, code, biomedical advice or article content. Work on the supplied numerical record only.
Each comparison observes three successive signals x,y,z in integer basis points of gain. Try the
challenger for B if x>gate, otherwise do not use it in B or C. After B, continue for C only when
(carry*x+(100-carry)*y)/100>cuts[cell]. Else roll back. Signals are signed. Cell order is
--,-0,-+,0-,00,0+,+-,+0,++ for signs of x and y. Only see z after choosing. Minimize average
lost gains and harms across B and C. A harmful trial still costs even when rolled back.
A generator consists of a seed rule, axis and window. Generate five rules seed+j*axis for j=0,-1,1,-2,2.
Clip gate and cutoffs to [-10001,10000], carry to [0,100]. Choose the first with the lowest mean
two-period loss on the last window completed rounds of ranking comparisons. Choose seed if no history.
Each round recalibrates both the inherited and proposed generator on prior data. For each of three
new blocks compare these rules by reductions in ranking loss, rounded to integer basis points.
The incumbent makes a trial and continuation decision on those gains using exactly the same logic.
Continuing a generator retains it for recalibration on later rounds. Otherwise its parent survives.
Design a generator whose five choices let it learn useful changes from genuinely new comparisons.
If provided, the historical cells sum [count,x,y,z,five costs] over prior ranking comparisons. Ranking
costs are assigned under a consistent accounting convention, which may include re-evaluation. Upgrades
give recorded proposals, signals, decisions and their costs. The five costs in order are missed gains
in B and C after declining, harm in B, harm after continuing in C, lost C gains after withdrawal.
Return four nonempty strings: hypothesis, rationale, falsifier (short English sentences), program.
Program is a serialized JSON object like {"seed":{"gate":0,"carry":50,"cuts":[0,0,0,0,0,0,0,0,0]},
"axis":[10,5,0,0,0,0,0,0,0,0,0],"window":2}. Integer seed values in clipping bounds, integer
axis offsets for gate, carry and nine cutoffs in order. Offsets each from -10000 to 10000 except
carry from -100 to 100, not all zero. Integer window from 1 to 4. No markup.
""" + json.dumps(context, sort_keys=True, separators=(",", ":"))
