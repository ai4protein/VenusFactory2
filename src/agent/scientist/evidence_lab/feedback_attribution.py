"""Learning a two-stage admission policy from delayed, paired retrieval outcomes.

All effects are integer basis points. Only explicit data, never executable text,
can cross the model boundary. This is an offline experiment.
"""
from __future__ import annotations

from hashlib import sha256
import json
from fractions import Fraction

from .screening import unique

INITIAL = dict(gate=0, carry=0, cuts=[0]*9)
AVERAGE = dict(gate=-10001, carry=50, cuts=[0]*9)
CELLS = ("--", "-0", "-+", "0-", "00", "0+", "+-", "+0", "++")
ACTIONS = ("reject", "rollback", "accept")


def parse(raw):
    obj = json.loads(raw, object_pairs_hook=unique)
    if type(obj) != dict or set(obj) != {"hypothesis", "program", "falsifier", "rationale"}:
        raise ValueError("Incomplete response")
    if any(type(text) != str or not text.strip() for text in obj.values()):
        raise ValueError("Missing content")
    rule = json.loads(obj["program"], object_pairs_hook=unique)
    if type(rule) != dict or set(rule) != set(INITIAL):
        raise ValueError("Bad keys")
    if type(rule["carry"]) != int or not 0 <= rule["carry"] <= 100:
        raise ValueError("Bad carry")
    if type(rule["cuts"]) != list or len(rule["cuts"]) != 9:
        raise ValueError("Bad shape")
    if any(type(x) != int or not -10001 <= x <= 10000 for x in [rule["gate"], *rule["cuts"]]):
        raise ValueError("Bad cut")
    return rule


def cell(x, y):
    return 4 + 3*((x > 0)-(x < 0)) + (y > 0)-(y < 0)


def act(rule, x, y):
    if x <= rule["gate"]:
        return "reject"
    score = rule["carry"]*x + (100-rule["carry"])*y
    return "accept" if score > 100*rule["cuts"][cell(x, y)] else "rollback"


def loss(action, z):
    return max(0, z) - (action == "accept")*z


def regret(rule, block):
    losses = [loss(act(rule, x, y), z) for triple in block for x, y, z in triple]
    return Fraction(sum(losses), len(losses))


def advance(current, proposal, blocks, error=None):
    if len(blocks) != 2 or (proposal is None) != bool(error):
        raise ValueError("Incomplete upgrade")
    row = dict(before=current, proposal=proposal, after=current, error=error, action="failed")
    if proposal is not None:
        signals = [round(regret(current, b) - regret(proposal, b)) for b in blocks]
        action = act(current, *signals)
        row.update(signals=signals, action=action)
        if action == "accept":
            row["after"] = proposal
    return row


def shuffle(triple, key):
    """Derange delayed outcomes only. Keep the evidence and marginal costs intact."""
    if len(triple) < 2:
        raise ValueError("Not enough comparisons")
    order = sorted(range(len(triple)), key=lambda i: sha256(f"vf-null|{key}|{i}".encode()).digest())
    # One cycle of all reference slots, independent of outcome values.
    donor = dict(zip(order, order[1:] + order[:1], strict=True))
    return [(x, y, triple[donor[i]][2]) for i, (x, y, _) in enumerate(triple)]


def profile(history, rule):
    """Aggregate every earlier example under the *current* rule, including rejected ones."""
    cells = [[0]*7 for _ in CELLS]
    for block in history:
        for triple in block:
            for x, y, z in triple:
                row = cells[cell(x, y)]
                action = act(rule, x, y)
                row[0] += 1
                row[1] += x
                row[2] += y
                row[3] += z
                row[4 + ACTIONS.index(action)] += loss(action, z)
    return {label: values for label, values in zip(CELLS, cells, strict=True)}


def empirical(history):
    # Positive empirical mean implies accepting minimizes the past regret in a cell.
    # Under a tie or no evidence, average both signals without a veto.
    data = profile(history, AVERAGE)
    return dict(AVERAGE, cuts=[-10001 if r[3] > 0 else 10000 if r[3] < 0 else 0 for r in data.values()])


def prompt(chain, generation, current, history):
    data = dict(chain=chain, generation=generation, current=current,
                previous=profile(history, current) if history else {})
    return """Scientist. Improve your rule for accepting, rejecting or reversing a proposed change
in the ranking of literature. No tools, code, medical advice or interventions. Only propose numbers.
All gains are integer basis points. x,y are changes in recall on two separate question families.
Reject immediately when x <= gate. Otherwise assign the signs of x,y to one of nine cells
in order --,-0,-+,0-,00,0+,+-,+0,++. Accept if (carry*x+(100-carry)*y)/100 exceeds the
cut for that cell. Otherwise roll back. Rejection and rollback both keep the old ranking.
The goal is low average regret on another family. If its gain z is positive, declining costs z.
If negative, accepting costs -z. A tie costs nothing. All proposals receive delayed evaluation.
For each sign cell the previous array, if available, is [count,sum_x,sum_y,sum_z,
false_rejection_cost,false_rollback_cost,false_acceptance_cost]. These are totals, not means,
replaying the CURRENT rule on earlier examples. Historical outcomes may be noisy or uninformative.
Your current rule ALSO decides whether to adopt its own replacement using reductions of mean regret
as x and y on two new groups. Only acceptance updates the rule. Aim to generalize to new rankings.
Provide exactly four strings: hypothesis, rationale and falsifier each one short English sentence,
and program a JSON string with exactly three fields as in
{"gate":0,"carry":0,"cuts":[0,0,0,0,0,0,0,0,0]}.
Integer carry 0 to 100. Integer gate and nine integer cuts -10001 to 10000 inclusive.
No markdown.
""" + json.dumps(data, sort_keys=True, separators=(",", ":"))
