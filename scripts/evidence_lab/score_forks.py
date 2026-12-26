"""Descriptive matched continuations of the recorded parent states.

The same external triples are reused for every branch. Differences apply to
one conditional proposal or retained state. They cannot be added to estimate
a new trajectory. Every scheduled pair contributes equally within its stratum.
"""
from __future__ import annotations

from collections import Counter
from itertools import product
from math import gcd

from .memory_panel import Panel, chunks, dm


BRANCHES = ("record", "replay")
STAGES = ("proposed", "retained")
POSITIONS = tuple(product(range(1, 7), range(2, 6)))


def _validate(design, forks):
    anchor, menu = design["anchor"], design["menu"]
    if anchor not in dm.BANK or menu != [w for w in dm.BANK if w != anchor]:
        raise ValueError("Unexpected anchor or comparison menu")
    pairs, slots = {}, set()
    for fork in forks:
        key = fork["chain"], fork["generation"]
        if (any(type(x) is not int for x in key) or key not in POSITIONS or key in pairs
                or type(fork["identical"]) is not bool):
            raise ValueError("Invalid position, duplicate pair or missing prompt comparison")
        if fork["record"]["before"] != fork["replay"]["before"]:
            raise ValueError("Unmatched parents")
        for arm in BRANCHES:
            row = fork[arm]
            if type(row["slot"]) is not str or not row["slot"] or row["slot"] in slots:
                raise ValueError("Missing or reused slot")
            slots.add(row["slot"])
            before, candidate = row["before"], row["proposal"]
            expected = before
            if candidate is None:
                if not row["error"]:
                    raise ValueError("Unexplained missing proposal")
            else:
                if row["error"]:
                    raise ValueError("Inconsistent proposal status")
                for action in ("anchor_check", "rank", "upgrade"):
                    if row[action] != dm.triage(before["rule"], row[action]["gains"]):
                        raise ValueError("Inconsistent decision")
                parent = anchor if row["anchor_check"]["action"] == "accept" else before["weights"]
                expected = dict(weights=candidate["weights"] if row["rank"]["action"] == "accept" else parent,
                                rule=candidate["rule"] if row["upgrade"]["action"] == "accept" else before["rule"])
            if expected != row["after"]:
                raise ValueError("Unexpected retained state")
        pairs[key] = fork
    if len(pairs) != len(POSITIONS):
        raise ValueError("Incomplete conditional panel")
    return [pairs[k] for k in POSITIONS]


def _measure(values, chains, scale, direction):
    """Each tuple contains record and replay integer totals over a common triple."""
    n = len(values)
    if not n:
        return dict(record=None, replay=None, pp=None, by_chain={}, leave_chain=None, leave_triple=None,
                    paired=dict(wins=0, losses=0, ties=0))
    m = len(values[0][0])
    denom = scale*m*n
    sums = [sum(sum(row[i]) for row in values) for i in (0, 1)]
    counts = Counter(chains)
    totals = Counter()
    columns = [0]*m
    signs = Counter()
    for c, (left, right) in zip(chains, values, strict=True):
        delta = direction*(sum(left)-sum(right))
        totals[c] += delta
        signs["wins" if delta > 0 else "losses" if delta < 0 else "ties"] += 1
        for j, (a, b) in enumerate(zip(left, right, strict=True)):
            columns[j] += direction*(a-b)
    gain = direction*(sums[0]-sums[1])
    by_chain = {str(c): totals[c]/(counts[c]*m*scale) for c in sorted(counts)}
    leave_chain = [(gain-total)/((n-counts[c])*m*scale) for c, total in totals.items() if counts[c] < n]
    leave_triple = [(gain-col)/(n*(m-1)*scale) for col in columns]
    return dict(record=sums[0]/denom, replay=sums[1]/denom, pp=gain/denom, by_chain=by_chain,
                leave_chain=[min(leave_chain), max(leave_chain)] if leave_chain else None,
                leave_triple=[min(leave_triple), max(leave_triple)],
                paired={k: signs[k] for k in ("wins", "losses", "ties")})


def _normalized(weights):
    factor = gcd(*weights)
    return [w//factor for w in weights]


def _parameters(left, right):
    """Raw differences use the order record minus replay, including the nine cuts."""
    a, b = left["rule"], right["rule"]
    w, v = left["weights"], right["weights"]
    return dict(equal_parameters=left == right, equal_rules=a == b, equal_weights=w == v,
                proportional_weights=_normalized(w) == _normalized(v),
                delta=dict(gate=a["gate"]-b["gate"], carry=a["carry"]-b["carry"],
                           cuts=[x-y for x, y in zip(a["cuts"], b["cuts"], strict=True)],
                           weights=[x-y for x, y in zip(w, v, strict=True)]))


def score_forks(rows, design, forks):
    """Score 24 paired branches once each on graded external judgements.

    Outcomes are in percentage points. Risk gain is replay regret minus record
    regret. Quality gain is record utility minus replay utility. Each pair has
    the same weight. Omitted-chain ranges use only chains in the stratum.
    Paired wins, losses and ties count forks after averaging all triples.
    An invalid attempt contributes its own parent at both stages. Equality
    counts use effective parameters, so report invalid slots alongside them.
    """
    ordered = _validate(design, forks)
    data = Panel(rows, source="expert")
    groups, omitted = chunks(data.families, "external")
    if len(groups) != 50:
        raise ValueError("Expected 50 external triples")
    common = [[v for line in data.common(g, design["anchor"], design["menu"]) for v in line]
              for g in groups]
    per_group = len(common[0])
    rule_cache, weight_cache = {}, {}

    def evaluate(state):
        r, w = state["rule"], state["weights"]
        key = r["gate"], r["carry"], *r["cuts"]
        if key not in rule_cache:
            actions, losses = [], []
            for group in common:
                acts = [dm.gate.act(r, x, y) for x, y, _ in group]
                losses.append(sum(dm.gate.loss(a, item[2]) for a, item in zip(acts, group, strict=True)))
                actions.extend(acts)
            rule_cache[key] = actions, losses
        if tuple(w) not in weight_cache:
            weight_cache[tuple(w)] = [sum(data.score(f, w) for f in g) for g in groups]
        actions, losses = rule_cache[key]
        return actions, losses, weight_cache[tuple(w)]

    measures = {}
    for i, fork in enumerate(ordered):
        for stage in STAGES:
            states = [fork[arm]["after"] if stage == "retained" else fork[arm]["proposal"] or fork[arm]["before"]
                      for arm in BRANCHES]
            (a, x, u), (b, y, v) = map(evaluate, states)
            changes = dict(action_changes=sum(i != j for i, j in zip(a, b, strict=True)),
                           choice_changes=sum((i == "accept") != (j == "accept") for i, j in zip(a, b, strict=True)),
                           comparisons=len(a), credit_triples_changed=sum(p != q for p, q in zip(u, v, strict=True)))
            measures[i, stage] = dict(**_parameters(*states), **changes, risk=(x, y), quality=(u, v))

    def summary(ids, *, individual=False):
        chosen = [ordered[i] for i in ids]
        chains = [x["chain"] for x in chosen]
        result = dict(pairs=len(ids), failures={a: sum(bool(f[a]["error"]) for f in chosen) for a in BRANCHES})
        valid = [f for f in chosen if not f["record"]["error"] and not f["replay"]["error"]]
        result["both_valid"] = len(valid)
        for key in ("upgrade", "rank", "anchor_check"):
            result[key+"_disagreements"] = sum(f["record"][key]["action"] != f["replay"][key]["action"]
                                               for f in valid)
        for stage in STAGES:
            records = [measures[i, stage] for i in ids]
            values = {key: sum(entry[key] for entry in records) for key in
                      ("equal_parameters", "equal_rules", "equal_weights", "proportional_weights",
                       "action_changes", "choice_changes", "comparisons", "credit_triples_changed")}
            values["risk"] = _measure([r["risk"] for r in records], chains, per_group*100, -1)
            values["quality"] = _measure([r["quality"] for r in records], chains, 300, 1)
            if individual:
                values["delta"] = records[0]["delta"]
            result[stage] = values
        return result

    pairs = [dict(chain=f["chain"], generation=f["generation"], identical=f["identical"],
                  slots={a: f[a]["slot"] for a in BRANCHES}, **summary([i], individual=True))
             for i, f in enumerate(ordered)]
    strata = dict(all=list(range(len(ordered))),
                  identical=[i for i, f in enumerate(ordered) if f["identical"]],
                  different=[i for i, f in enumerate(ordered) if not f["identical"]])
    return dict(panel=dict(triples=len(groups), omitted=omitted, changes=len(design["menu"]),
                           pairs=len(pairs), slots=2*len(pairs)),
                pairs=pairs, groups={name: summary(ids) for name, ids in strata.items()},
                scope="One-step continuations conditional on recorded parents. Positive gains favour record. "
                      "Repeated triples and parents do not represent independent replications. "
                      "No full-path or causal effect is estimated.")
