"""Research-only memory for bibliographic ranking and admission decisions.

No files, network, dynamic code, tools or production actions. A rule may update
itself only on fresh evidence. The candidate, its parent and delayed feedback
remain distinct records even when the candidate is rejected or reversed.
"""
from __future__ import annotations

from fractions import Fraction
from hashlib import sha256
from itertools import combinations
import json

from . import feedback_attribution as gate

START = gate.AVERAGE
METHODS = ("BM25", "coverage", "trigram", "tfidf", "jaccard")
BANK = [list(map(int, (i in indices for i in range(5))))
        for n in (5, 1, 2) for indices in combinations(range(5), n)]
ARMS = ("record", "replay", "permuted", "state")
ALL = ARMS + ("empirical",)


def parse(raw):
    obj = json.loads(raw, object_pairs_hook=gate.unique)
    if type(obj) is not dict or type(obj.get("program")) is not str:
        raise ValueError("Expected a structured proposal")
    body = json.loads(obj["program"], object_pairs_hook=gate.unique)
    if type(body) is not dict or set(body) != {"gate", "carry", "cuts", "weights"}:
        raise ValueError("Invalid fields")
    weights = body.pop("weights")
    if (type(weights) is not list or len(weights) != 5 or
            any(type(w) is not int or not 0 <= w <= 100 for w in weights) or not any(weights)):
        raise ValueError("Invalid weights")
    rule = gate.parse(json.dumps(dict(obj, program=json.dumps(body))))
    return dict(rule=rule, weights=weights)


def utility(rule, panel):
    """Negative regret of a rule on the common anchor/challenger menu, in basis points."""
    costs = [gate.loss(gate.act(rule, x, y), z) for triple in panel for x, y, z in triple]
    return -Fraction(sum(costs), len(costs))


def triage(rule, gains):
    x, y, z = gains
    action = gate.act(rule, x, y)
    return dict(action=action, gains=list(gains), cost=gate.loss(action, z))


def update(current, proposal, error, anchor, panels, values):
    """values(weights) returns means on three fresh, disjoint blocks. Block 3 is delayed."""
    if len(panels) != 3 or (proposal is None) != bool(error):
        raise ValueError("Invalid transition")
    policy = current["rule"]
    parent = current["weights"]
    row = dict(before=current, after=current, proposal=proposal, error=error)
    if error:
        return row
    # A voluntary return to the portable anchor precedes each test of a new ranker.
    def gains(left, right):
        return [round(b-a) for a, b in zip(values(left), values(right), strict=True)]

    fallback = triage(policy, gains(parent, anchor))
    base = anchor if fallback["action"] == "accept" else parent
    rank = triage(policy, gains(base, proposal["weights"]))
    upgrade = triage(policy, [round(utility(proposal["rule"], block)-utility(policy, block))
                              for block in panels])
    after = dict(rule=proposal["rule"] if upgrade["action"] == "accept" else policy,
                 weights=proposal["weights"] if rank["action"] == "accept" else base)
    return dict(row, anchor_check=fallback, rank=rank, upgrade=upgrade, after=after)


def permute(values, key):
    """A value-blind hash permutation, including fixed points."""
    return [values[i] for i in sorted(range(len(values)), key=lambda j:
            sha256(f"vf-memory|null|{key}|{j}".encode()).digest())]


def memory(chain, arm, path, blocks, menu):
    """Render the same sign-cell totals from actual records or current-rule replay."""
    if arm not in ALL or len(blocks) != 3*len(path):
        raise ValueError("History length or arm")
    if not path or arm == "state":
        return {}
    active = path[-1]["after"]["rule"]
    table = {k: [0]*7 for k in gate.CELLS}
    evidence = [0 for _ in menu]
    n = 0
    for b, block in enumerate(blocks):
        old = active if arm == "replay" else path[b//3]["before"]["rule"]
        for t, triple in enumerate(block):
            z = [r[2] for r in triple]
            if arm == "permuted":
                z = permute(z, f"{chain}|{b}|{t}")
            for j, ((x, y, _), future) in enumerate(zip(triple, z, strict=True)):
                action = gate.act(old, x, y)
                row = table[gate.CELLS[gate.cell(x, y)]]
                row[0] += 1
                row[1] += x
                row[2] += y
                row[3] += future
                row[4+gate.ACTIONS.index(action)] += gate.loss(action, future)
                evidence[j] += future
            n += 1
    outcomes = []
    for i, entry in enumerate(path):
        if entry["error"]:
            outcomes.append(dict(round=i+1, failed=True))
            continue
        old = active if arm == "replay" else entry["before"]["rule"]
        summary = dict(round=i+1, proposed=entry["proposal"])
        for event in ("rank", "upgrade", "anchor_check"):
            x, y, z = entry[event]["gains"]
            if arm == "permuted":
                # Permute delayed effects across rounds within each type only.
                past = [h[event]["gains"][2] for h in path if not h["error"]]
                j = sum(not h["error"] for h in path[:i])
                z = permute(past, f"{chain}|{event}|{len(path)}")[j]
            summary[event] = triage(old, (x, y, z))
        outcomes.append(summary)
    return dict(by_sign=table, menu_gain=[round(Fraction(z, n)) for z in evidence], decisions=outcomes)


def prompt(chain, generation, current, anchor, menu, history):
    context = dict(chain=chain, generation=generation, incumbent=current, anchor=anchor,
                   menu=menu, history=history)
    return """Scientist. Improve a literature ranking and the rule judging its next upgrade.
No tools, article text, code, biomedical advice or interventions. Propose integer parameters only.
Ranking weights combine reciprocal ranks 1/(60+rank) of BM25, word coverage, character trigram
cosine, TF-IDF cosine and word Jaccard similarity, in that order. The anchor is always available.
Maximize top-ten relevance and minimize regret relative to the better ranking in each pair.
On independent samples x and y are signed gains over the parent in basis points. Reject if x<=gate.
Otherwise accept if (carry*x+(100-carry)*y)/100 exceeds cuts[cell], else roll back. Cell order
by signs of x,y is --,-0,-+,0-,00,0+,+-,+0,++. A third sample reveals z only after the choice.
Accepting a loss costs -z. Rejecting or reversing a gain costs z. Other choices cost zero.
The incumbent first judges returning to the anchor, then tests your weights against the survivor,
and separately judges your new rule on two blocks of reductions in regret over the common menu.
Only acceptances change the state. History when supplied may include replayed or noisy evidence.
Each by_sign row contains count, sums x,y,z, false rejection, false rollback and false acceptance
costs on anchor versus menu comparisons. menu_gain gives average delayed gains in menu order.
Past decisions contain x,y,z as gains, action and cost for ranking, rule and anchor checks.
Use the evidence available to improve future choices under transfer. Prefer testable hypotheses.
Output four strings: hypothesis, rationale, falsifier (each one short English sentence) and
program, a JSON string like {"weights":[1,1,1,1,1],"gate":-10001,"carry":50,"cuts":[0,0,0,0,0,0,0,0,0]}.
Five integer weights 0..100, not all zero. Integer carry 0..100. Integer gate and nine integer
cuts -10001..10000. No markup.
""" + json.dumps(context, sort_keys=True, separators=(",", ":"))
