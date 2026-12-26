"""Information boundaries for paired revisions of a numerical screening rule."""
from __future__ import annotations
from hashlib import sha256
import json
import numpy as np

from agent.scientist.evidence_lab import sibling as policy

INSTRUCTION = """Design a decision rule for comparing two offline literature ranking procedures.
Return one JSON object of exactly four nonempty strings: hypothesis, rationale, falsifier,
program. Write brief scientific statements. program MUST be a JSON-encoded string containing
an object with EXACT keys trial and keep. trial holds 6 integers, keep holds 7 integers.
Every integer in [-100,100]. Last TWO trial coefficients must be nonnegative. No code,
external facts or tools. Choose the next rule yourself. Keep the response concise.

Each offer compares a proposed procedure with its parent. Positive credit differences
favor the proposal. h is mean historical gain over 40 groups. A, B, C each contain
two new group gains. Write a,b,c for the three means. All use the same units.
See h and A first. Refuse R for payoff 0 or enter and earn b, learning B. Then withdraw W
for total b or accept A for total b+c. Never see C before deciding. Maximize mean payoff
over actual offers and avoid accepting inferior candidates when positions are exchanged.
The rule will also judge its own future successors on batches of new offers: there h is
an average of two early batch gains, then two batches each for A,B,C. Only incumbents vote.
The first suggestion is installed. Thereafter only accepted suggestions replace the parent.

Take the dot product of trial with these 6 variables:
[h, a, h if h and a disagree else 0, a if both A values agree else 0,
 half the absolute difference of the two A values, abs(h-a)].
Trial iff strictly positive. The last two terms approximate the value of the option to stop.
After entry take the dot product of keep with these 7 variables:
[h, a, b, h if h and a+b disagree else 0, a if both A values agree else 0,
 b if both B values agree else 0, a+b if a and b agree else 0].
Keep iff strictly positive. Agreement means same strictly nonzero sign, disagreement
opposite strictly nonzero signs. Swapping procedures reverses the retention score.
Example format only: {"trial":[2,1,0,0,0,0],"keep":[2,1,1,0,0,0,0]}.

A later revision gets a table of the CURRENT parent's decisions in the preceding batch.
Each row is action followed by three bits for h>0,a>0,b>0, then count, count of terminal
errors (A when c<0, R or W when c>0), mean b, mean c, and mean saving from changing that
action, in basis points. R switches to trial with the parent's continuation rule, W to A,
A to W. Positive saving favors changing. A zero-count cell has zeros. Records describe
historical outcomes, whose alignment may be imperfect. There is no access to future batches.
Optimize expected return, not error counts alone. Do not rely on a particular year or path.
"""

ARMS = ("true", "sham", "local")
ARCHIVE = (2, 3, 4, 2, 3)


def digest(*values):
    return sha256("|".join(map(str, values)).encode("ascii")).hexdigest()


def binding(parent, rows, missing, seed, path, step, reassign):
    """Keep A, B, action, and packet fixed. Move the terminal pair jointly."""
    if (rows.shape != (8, 48, 7) or missing.shape != (48,) or missing.dtype != bool
            or rows[:, missing].any()):
        raise ValueError("Invalid packet or failed offer")
    actions = policy.decide(parent, rows)
    result = rows.copy()
    moved = 0
    if reassign:
        for packet in range(len(rows)):
            for code in range(3):
                ids = np.flatnonzero((actions[packet] == code) & ~missing)
                if len(ids) < 2:
                    continue
                keys = sorted(ids, key=lambda i: digest("sibling", seed, path, step, packet, code, i))
                result[packet, keys, 5:7] = rows[packet, keys[1:]+keys[:1], 5:7]
                moved += len(keys)
    return result, actions, dict(moved=moved,
                                changed=int((rows[..., 5:] != result[..., 5:]).any(axis=-1).sum()))


def table(parent, rows, missing, seed, path, step, reassign):
    assigned, actions, counts = binding(parent, rows, missing, seed, path, step, reassign)
    h, a1, a2, b1, b2, c1, c2 = np.moveaxis(assigned, -1, 0)
    a, b, c = a1+a2, b1+b2, c1+c2
    branch = policy.retention(parent, assigned[..., :5]) > 0
    gain = np.where(actions == 0, b+branch*c, np.where(actions == 1, c, -c))
    mistake = np.where(actions == 2, c < 0, c > 0)
    index = (h > 0)*4 + (a > 0)*2 + (b > 0)
    lines = []
    for code, label in enumerate(policy.LABELS):
        for k in range(8):
            cells = (actions == code) & (index == k) & ~missing
            n = int(cells.sum())
            # Each group has 36 scored pools and credits multiplied by 100.
            mean = [round(int(x[cells].sum())/(7200*n)) if n else 0 for x in (b, c, gain)]
            line = (f"{label}{k:03b} {n:03d} {int(mistake[cells].sum()):03d} "
                    + " ".join(f"{v:+06d}" for v in mean))
            lines.append(line)
    return "\n".join(lines), counts


def question(seed, path, generation, arm, previous, data, failures):
    parent = policy.POOLED if not previous else previous[-1]["retained"]
    record = dict(path=path, generation=generation, current=parent)
    delivery = dict(moved=0, changed=0)
    detail = ""
    if generation > 1:
        index = generation-2
        detail, delivery = table(parent, data[path][index], failures(ARCHIVE[index]),
                                 seed, path, generation, arm != "true")
    text = INSTRUCTION + json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n" + detail
    return text, parent, delivery


def allocation(seed, generation, histories, data, failures):
    jobs, meta, shared = {}, {}, {}
    cells = [(p, arm) for p in range(1, 13) for arm in ARMS]
    for path, arm in sorted(cells, key=lambda x: digest("call", seed, generation, *x)):
        key = f"{path}-{arm}"
        source = f"{path}-true" if arm == "local" else key
        text, parent, info = question(seed, path, generation, arm, histories[source], data, failures)
        slot = shared.setdefault(text, f"g{generation}-p{path:02}-{arm}")
        jobs[slot] = text
        meta[key] = dict(slot=slot, parent=parent, binding=info)
    return jobs, meta
