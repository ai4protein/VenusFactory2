"""Paired assessment of admission rules on a common held-out panel.

Each cell of a chain-by-cluster matrix contains the same directed proposals.
Only chains and disjoint clusters contribute to uncertainty. Repeated use of
a cluster across proposals and checkpoints does not create independent cases.
"""
from __future__ import annotations

from collections import Counter
from math import sqrt
from statistics import variance

from agent.scientist.evidence_lab.feedback_attribution import INITIAL, act

ARMS = ("truth", "sham", "state", "empirical")
CHAINS = range(1, 7)
ACTIONS = ("accept", "reject", "rollback")
# t(df=5) quantile at 1 - 0.05/(2*6) for the six primary paired contrasts.
CRITICAL = 4.219309115883429


def _validate(paths, triples):
    if set(paths) != {(i, arm) for i in CHAINS for arm in ARMS}:
        raise ValueError("Missing or extra path")
    for path in paths.values():
        if len(path) != 4:
            raise ValueError("Expected four generations")
        rule = INITIAL
        for row in path:
            action, proposal = row["action"], row["proposal"]
            if ((proposal is None) != bool(row["error"]) or
                    (action != "failed" if proposal is None else action not in ACTIONS)):
                raise ValueError("Invalid proposal status")
            updated = proposal if action == "accept" else rule
            if row["before"] != rule or row["after"] != updated:
                raise ValueError("Discontinuous path")
            rule = updated
    if len(triples) < 6 or len(triples[0]) < 2:
        raise ValueError("Need six disjoint clusters and two proposals for sensitivity")
    for cluster in triples:
        if len(cluster) != len(triples[0]):
            raise ValueError("Unbalanced panel")
        for xyz in cluster:
            if len(xyz) != 3 or any(type(v) is not int or abs(v) > 10000 for v in xyz):
                raise ValueError("Invalid basis point gain")


def _action(rule, x, y):
    if rule == "keep":
        return "reject"
    if rule == "accept":
        return "accept"
    if rule == "mean":
        return "accept" if x + y > 0 else "rollback"
    return act(rule, x, y)


def _paired(gains):
    return dict(wins=sum(g > 0 for g in gains), losses=sum(g < 0 for g in gains),
                ties=gains.count(0))


def _evaluate(rules, panel, previous=None):
    # Flatten in chain, cluster, proposal order. Keep exact integer losses until aggregation.
    actions, losses = [], []
    errors, costs = Counter(), Counter()
    for rule in rules:
        for x, y, z in panel:
            a = _action(rule, x, y)
            cost = max(0, -z if a == "accept" else z)
            actions.append(a)
            losses.append(cost)
            if cost:
                errors[a] += 1
                costs[a] += cost
    denom = len(losses) * 100
    counts = Counter(actions)
    out = dict(regret_pp=sum(losses) / denom,
               costs_pp={"false_" + a: costs[a] / denom for a in ACTIONS},
               mistakes={"false_" + a: errors[a] for a in ACTIONS},
               actions={a: counts[a] for a in ACTIONS})
    if previous is not None:
        old_actions, old_losses = previous
        pairs = list(zip(old_actions, actions, strict=True))
        gains = [a - b for a, b in zip(old_losses, losses, strict=True)]
        out.update(changed_actions=sum(a != b for a, b in pairs),
                   changed_choices=sum((a == "accept") != (b == "accept") for a, b in pairs),
                   adjacent_gain_pp=sum(gains) / denom, paired=_paired(gains))
    return out, (actions, losses)


def _interval(gains, clusters, proposals):
    """Integer gains are paired before averaging within each resampling unit."""
    total = sum(gains)
    scale = 100 * len(gains)
    point = total / scale

    def marginal(sums):
        n = len(sums)
        means = [v * n / scale for v in sums]
        se = sqrt(variance(means) / n)
        deleted = [(total - v) * n / (scale * (n - 1)) for v in sums]
        return se, [min(deleted), max(deleted)], means

    stride = clusters * proposals
    chains = [sum(gains[i:i+stride]) for i in range(0, len(gains), stride)]
    groups = [0] * clusters
    for i in range(0, len(gains), proposals):
        groups[(i // proposals) % clusters] += sum(gains[i:i+proposals])
    chain_se, leave_chain, by_chain = marginal(chains)
    cluster_se, leave_cluster, _ = marginal(groups)
    se = sqrt(chain_se**2 + cluster_se**2)
    return dict(pp=point, se=se, chain_se=chain_se, cluster_se=cluster_se, by_chain=by_chain,
                adjusted=[point - CRITICAL * se, point + CRITICAL * se],
                leave_cluster=leave_cluster, leave_chain=leave_chain)


def score(paths, triples):
    """Score all generations, including failed upgrades that retained their parent.

    The caller supplies disjoint clusters of (gate, audit, outcome) triples in
    identical proposal order. Counts for paths pool six chains. Fixed controls
    are counted once. A win means lower regret than the previous rule or paired
    comparator. In acceleration, positive means larger gains in the second half.
    """
    _validate(paths, triples)
    panel = [p for cluster in triples for p in cluster]
    n, m = len(triples), len(triples[0])
    arms, losses = {}, {}
    for arm in ARMS:
        arms[arm] = []
        previous = None
        for generation in range(5):
            rules = [paths[i, arm][generation-1]["after"] if generation else INITIAL for i in CHAINS]
            row, previous = _evaluate(rules, panel, previous)
            arms[arm].append(row)
            losses[arm, generation] = previous[1]

    controls = {name: _evaluate([name], panel)[0] for name in ("keep", "accept", "mean")}
    contrasts = {}
    final = losses["truth", 4]
    for name, ref in (("sham", ("sham", 4)), ("state", ("state", 4)),
                      ("empirical", ("empirical", 4)), ("initial", ("truth", 0)),
                      ("g1_to_g4", ("truth", 1))):
        gains = [v - u for v, u in zip(losses[ref], final, strict=True)]
        contrasts[name] = dict(_interval(gains, n, m), paired=_paired(gains))
        if name == "sham":
            total = sum(gains)
            contrasts[name]["leave_proposal_pp"] = [
                (total - sum(gains[j::m])) / (100 * len(CHAINS) * n * (m - 1)) for j in range(m)]
    acceleration = [2*b - a - c for a, b, c in
                    zip(losses["truth", 0], losses["truth", 2], final, strict=True)]
    contrasts["acceleration"] = _interval(acceleration, n, m)
    support = _paired([z for _, _, z in panel])
    return dict(panel=dict(clusters=n, proposals=m, chains=len(CHAINS), future=support),
                arms=arms, controls=controls, contrasts=contrasts)
