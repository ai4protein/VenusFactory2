"""Matched prompts for proposal generation on already observed numerical cases.

All inputs are supplied by the caller. No model requests, file access or scores
from an external assessment enter this module.
"""
from hashlib import sha256
import json

from src.agent.scientist.evidence_lab import feedback_operator as policy


ARMS = ("paired", "mixed", "pooled")
NAMES = ("reject", "accept", "rollback")
BINS = 5
MIN_PER_BIN = 4
GROUP = 144
PER_BATCH = 16*GROUP

INSTRUCTION = """Scientist. Propose an absolute replacement learner for bibliographic ranking decisions.
Use only the numerical history below. No tools, articles, code or biomedical advice.
Aim to reduce loss on unfamiliar cases after fitting on separate adaptation examples.

h is historical challenger minus incumbent credit. x,y,z are differences on successive
pools in signed basis points. A trial earns y and continuing earns z. Initially reject
if x<=0. Otherwise try and accept if x+y>0, else roll back. Each example can change
only its initial branch. Learn a switch from the initial rule using these benefits:
reject -> try with original review: y+z*I(x+y>0). accept -> withdraw: -z.
rollback -> continue: z. The refusal decision cannot use y. No decision sees z.

For EACH initial branch provide integers [mask,H,X,n,t,backoff]. Group the adaptation
examples of that branch by matching selected features. Add mask bits:
1 sign(h), 2 min(5,abs(h)//H), 4 sign(x), 8 min(5,abs(x)//X), 16 sign(y),
32 min(5,abs(y)//X), 64 sign(x+y). Mask 0 pools the branch. Reject mask 0..15,
others 0..127. H 25..2000, X 1000..6000. At the first cell with n or more examples
(n=1..256), switch only if mean benefit strictly exceeds t (0..1000). If too few
examples, backoff 1 drops the highest active bit repeatedly. Backoff 0 stops.
An unsupported case stays unchanged. The new learner will be fit from scratch.

The parent was fit on separate examples. A null parent entry means no switch.
Each history stratum gives the initial branch and whether the parent switched (0/1).
Outcomes describe TOGGLING THE PARENT decision: making a switch if 0, undoing it if 1.
Positive is an error the parent could have avoided. Negative favors the parent.
Totals are [cases,positive count,negative count,positive bp,absolute negative bp].
Each equal-sized bin lists [min h,max h,median x,median y,outcomes]. Median y is null
for refusals. Each outcome bundle has the last four fields of totals for one bin.
When outcomes are null, bag lists those same bundles in numeric lexicographic order
without bin labels. Its order has no relation to bin order. Do not pair by position.
Totals include leftover examples and small strata. Treat summaries as noisy.

Return only JSON with exactly four nonempty strings: hypothesis, rationale, falsifier
(one short sentence each), and program (a serialized JSON object, not a patch).
Program format example:
{"reject":[1,100,1000,10,0,0],"accept":[17,150,1000,20,50,1],"rollback":[1,100,1000,10,0,0]}
History:
"""


def _hash(kind, *args):
    salt = f"vf-operator-fork-{kind}-v1"
    return sha256("|".join((salt, *map(str, args))).encode("ascii")).digest()


def _validate(rows, size):
    if (not isinstance(rows, (list, tuple)) or len(rows) != size
            or any(not isinstance(r, (list, tuple)) or len(r) != 4
                   or any(type(x) is not int or abs(x) > 10000 for x in r) for r in rows)):
        raise ValueError("Incorrect numerical development sample")


def _parent(program):
    if type(program) is not dict or set(program) != set(NAMES):
        raise ValueError("Unexpected parent fields")
    if all(v is None for v in program.values()):
        return
    for branch, spec in program.items():
        if (type(spec) is not list or len(spec) != 6
                or any(type(v) is not int or not a <= v <= b
                       for v, (a, b) in zip(spec, policy.LIMITS, strict=True))
                or branch == "reject" and spec[0] > 15):
            raise ValueError("Invalid parent learner")


def _package(batch, offset):
    """One group per year in the fixed historical order of the first path."""
    return [row for year in range(4) for row in
            batch[(4*year+offset)*GROUP:(4*year+offset+1)*GROUP]]


def _strata(rows, table):
    result = {(branch, changed): [] for branch in NAMES for changed in (0, 1)}
    for i, (h, x, y, z) in enumerate(rows):
        branch = policy.action(x, y)
        visible_y = None if branch == "reject" else y
        if branch == "reject":
            benefit = y+(z if x+y > 0 else 0)
        else:
            benefit = -z if branch == "accept" else z
        base = x > 0, x > 0 and x+y > 0
        changed = int(policy.decide(table, h, x, y) != base)
        result[branch, changed].append((i, h, x, visible_y, -benefit if changed else benefit))
    return result


def _outcomes(rows):
    positive = [r[-1] for r in rows if r[-1] > 0]
    negative = [r[-1] for r in rows if r[-1] < 0]
    return [len(positive), len(negative), sum(positive), -sum(negative)]


def _summaries(package, branch, changed, rows):
    """Select a divisible subset without consulting outcomes, then order by features."""
    width = len(rows)//BINS
    if width < MIN_PER_BIN:
        width = 0
    key = package, branch, changed
    ordered = sorted(rows, key=lambda r: _hash("rows", *key, r[0]))[:width*BINS]
    # Stable sorting uses the preceding hash order for exact feature ties.
    ordered.sort(key=lambda r: r[1:4])
    features, outcomes = [], []
    if width:
        for j in range(BINS):
            group = ordered[j*width:(j+1)*width]
            mid = (width-1)//2
            mx = sorted(r[2] for r in group)[mid]
            my = None if branch == "reject" else sorted(r[3] for r in group)[mid]
            features.append([group[0][1], group[-1][1], mx, my])
            outcomes.append(_outcomes(group))
    order = sorted(range(len(outcomes)), key=lambda j: _hash("labels", *key, j))
    labels = {"paired": outcomes, "mixed": [outcomes[j] for j in order], "pooled": [None]*len(order)}
    totals = [len(rows), *_outcomes(rows)]
    return {arm: dict(branch=branch, switched=changed, totals=totals, bin_n=width,
                      bag=sorted(outcomes) if arm == "pooled" else [],
                      bins=[[*f, v] for f, v in zip(features, values, strict=True)])
            for arm, values in labels.items()}


def packages(adaptation, blocks, parents):
    """Return {1..60: {paired, mixed, pooled}} with three complete prompts per package.

    Only development path 1 determines group allocation. A generation-one
    parent is reused for exactly five different packages. Calling this function
    does not determine request order or issue any requests.
    """
    _validate(adaptation, 40*GROUP)
    if not isinstance(blocks, dict) or 1 not in blocks or len(blocks[1]) != 15:
        raise ValueError("Expected the first development path with 15 batches")
    for batch in blocks[1]:
        _validate(batch, PER_BATCH)
    if not isinstance(parents, dict) or set(parents) != set(map(str, range(1, 13))):
        raise ValueError("Expected twelve frozen parents")
    feedback = policy.gains(adaptation)
    fitted = {}
    for name, program in parents.items():
        _parent(program)
        fitted[name] = policy.fit(program, feedback)
    result = {}
    for package in range(1, 61):
        block, offset = divmod(package-1, 4)
        name = str(1+(package-1) % 12)
        rows = _package(blocks[1][block], offset)
        strata = [_summaries(package, branch, changed, records)
                  for (branch, changed), records in _strata(rows, fitted[name]).items() if records]
        result[package] = {}
        for arm in ARMS:
            state = dict(parent=parents[name], strata=[s[arm] for s in strata])
            result[package][arm] = INSTRUCTION+json.dumps(state, separators=(",", ":"), sort_keys=True)
    return result
