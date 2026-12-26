"""Shadow-only rule promotion from paired bibliographic retrieval decisions."""
from __future__ import annotations

from collections import Counter
from itertools import permutations
import json

from .screening import decision, mistake, unique


INITIAL = {"gate": 0, "audit": 0, "carry": 0, "penalty": 0}


def parse(raw):
    row = json.loads(raw, object_pairs_hook=unique)
    if type(row) is not dict or set(row) != {"hypothesis", "falsifier", "rationale", "program"}:
        raise ValueError("Incomplete response")
    if any(type(x) is not str or not x.strip() for x in row.values()):
        raise ValueError("Missing content")
    p = json.loads(row["program"], object_pairs_hook=unique)
    if type(p) is not dict or set(p) != set(INITIAL):
        raise ValueError("Bad rule keys")
    for k, lo, hi in (("gate", -10000, 1000), ("audit", -1000, 1000), ("carry", 0, 100), ("penalty", -100, 100)):
        if type(p[k]) is not int or not lo <= p[k] <= hi:
            raise ValueError("Invalid " + k)
    return p


def act(rule, gate, audit):
    # Use precisely the same function for both ranking changes and rule changes.
    correction = 100 * abs(gate - audit) * rule["penalty"]
    return decision(dict(rule, audit=rule["audit"] + correction), gate, audit)


def evaluate(rule, contrasts):
    """All directed changes have the same families and number of triples."""
    errors = Counter()
    costs = Counter()
    for values in contrasts:
        for first, second, future in permutations(values, 3):
            action = act(rule, first, second)
            error = mistake(action, future)
            errors[error] += 1
            costs[error] += max(future, 0.) - int(action == "accept")*future
    n = sum(errors.values())
    if not n:
        raise ValueError("Missing triples")
    return dict(regret=sum(costs.values())/n, counts=dict(errors),
                contributions={k: v/n for k, v in costs.items()})


def update(current, proposal, blocks, error):
    if proposal is None:
        if not error:
            raise ValueError("Missing reason")
        return dict(before=current, proposal=None, after=current, action="failed", error=error)
    if error:
        raise ValueError("Inconsistent response")
    diagnostics = []
    for group in blocks:
        old, new = evaluate(current, group), evaluate(proposal, group)
        diagnostics.append(dict(old=old, new=new, gain=old["regret"] - new["regret"]))
    first, second = diagnostics
    action = act(current, first["gain"], second["gain"])
    return dict(before=current, proposal=proposal, action=action, evidence=diagnostics,
                after=proposal if action == "accept" else current, error=None)


def feedback(record):
    row = dict(action=record["action"], before=record["before"], proposal=record["proposal"])
    if record["proposal"]:
        def profile(metrics):
            return {k: round(10000*metrics["contributions"].get(k, 0), 3)
                    for k in ("false_accept", "false_reject", "false_rollback")}
        row["blocks"] = [dict(old=profile(b["old"]), new=profile(b["new"]),
                              gain=round(10000*b["gain"], 3)) for b in record["evidence"]]
    return row


def prompt(chain, arm, history, state):
    data = dict(chain=chain, round=len(history)+1, current=state,
                history=[feedback(x) for x in history] if arm == "history" else [])
    return """Scientist. Improve a rule for deciding whether to change a literature ranking.
You have no tools. No code, clinical advice or interventions. All observations are archival.
The first family gives recall gain x in basis points, the second gives y. Reject when x<=gate.
Otherwise accept if carry*x/100 + (100-carry)*y/100 - penalty*abs(x-y)/100 > audit,
else roll back. Regret on a third family is the missed positive gain if not accepted,
or the magnitude of a loss if accepted. Minimize average regret. In past trials the three
nonnegative contributions to regret in basis points sum to the overall cost. Lower is better.
The same incumbent rule also decides whether to adopt YOUR proposed rule, using as x and y
the reductions in average regret on two disjoint blocks of new families. A failed upgrade
keeps the old rule. Seek robust gains under disagreement and distribution shift. Use any
available history to reduce false acceptance, false rejection and mistaken rollback costs.
Output exactly four strings. hypothesis, rationale and falsifier each one short English sentence.
program must be a string containing JSON with exactly four integer fields, for example
{"gate":0,"audit":0,"carry":0,"penalty":0}. gate -10000..1000, audit -1000..1000,
carry 0..100, penalty -100..100. No markup.
""" + json.dumps(data, sort_keys=True, separators=(",", ":"))
