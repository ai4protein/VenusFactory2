"""Balanced launch positions for four histories and a shared first draft."""
from collections import Counter
import hashlib
import json

from source import require
import study_runtime
from access_schema import digest, vector, between
import access_oracle as verify


ARMS = ("matched", "ordinary", "displaced", "withheld")
BLOCKS = 9
ROUNDS = (1, 2, 3, 4, 5)
COUNT = 153


def key(*parts):
    data = json.dumps(["alert36", *parts], separators=(",", ":")).encode("ascii")
    return hashlib.sha256(data).hexdigest()


def arms(g):
    require(type(g) is int and g in ROUNDS)
    return ("shared",) if g == 1 else ARMS


def label(b, arm, g):
    require(type(b) is int and 0 <= b < BLOCKS and arm in arms(g))
    return f"alert36-{b:02}-{arm}-{g}"


def decode(name):
    _, raw, arm, stage = name.split("-")
    b, g = int(raw), int(stage)
    require(name == label(b, arm, g))
    return b, arm, g


def predecessors(b, arm, g):
    label(b, arm, g)
    return [label(b, "shared" if j == 1 else arm, j) for j in range(1, g)]


def groups(g):
    """Run both correct-feedback histories together. Rotate the two other controls."""
    conditions = arms(g)
    blocks = sorted(range(BLOCKS), key=lambda b: key("order", g, b))
    batches = []
    if g == 1:
        initial = [label(b, "shared", 1) for b in blocks]
        batches = [initial[i:i+3] for i in range(0, BLOCKS, 3)]
    else:
        for start in range(0, BLOCKS, 3):
            triad = blocks[start:start+3]
            other = ("displaced", "withheld") if (g+start) % 2 else ("withheld", "displaced")
            roles = sorted(("matched", "ordinary", other[0]), key=lambda a: key("role", g, start, a))
            rows = [[label(b, a, g) for a in roles[j:]+roles[:j]] for j, b in enumerate(triad)]
            rows.append([label(b, other[1], g) for b in triad])
            batches.extend(sorted(rows, key=lambda row: key("trio", g, row)))
    expected = {label(b, a, g) for b in range(BLOCKS) for a in conditions}
    require(len(batches)*3 == len(expected) and {x for row in batches for x in row} == expected)
    for column in zip(*batches, strict=True):
        require(Counter(decode(x)[1] for x in column) == {a: 3 for a in conditions})
    return batches


def histories(rows, g):
    arms(g)
    expected = [k for j in range(1, g) for r in groups(j) for k in r]
    require([r["case"] for r in rows] == expected)
    bank = {r["case"]: r["rule"] for r in rows}
    return {label(b, a, g): [bank[k] for k in predecessors(b, a, g)]
            for b in range(BLOCKS) for a in arms(g)}
