"""Offline supervision for a literature screening policy. No runtime or execution hooks."""
from __future__ import annotations

import csv
from dataclasses import dataclass
from functools import lru_cache
import json
from statistics import mean

BASE = {"cut": 1, "low": [1, 0, 0, 0, 0, 0], "high": [1, 0, 0, 0, 0, 0],
        "gate": 0, "audit": 0, "carry": 0}
ARMS = ("feedback", "masked", "fixed")
BASIS = ("seed", "lexical", "title", "positive", "contrast", "bayes")


def unique(entries):
    if len(entries) != len(dict(entries)):
        raise ValueError("Repeated key")
    return dict(entries)


def parse(raw):
    obj = json.loads(raw, object_pairs_hook=unique)
    fields = {"hypothesis", "rationale", "falsifier", "program"}
    if not isinstance(obj, dict) or set(obj) != fields or any(
            type(v) is not str or not v.strip() for v in obj.values()):
        raise ValueError("Incomplete response")
    p = json.loads(obj["program"], object_pairs_hook=unique)
    if not isinstance(p, dict) or set(p) != set(BASE):
        raise ValueError("Unknown program")
    for k, lo, hi in (("cut", 1, 100), ("gate", -1000, 1000), ("audit", -1000, 1000), ("carry", 0, 100)):
        if type(p[k]) is not int or not lo <= p[k] <= hi:
            raise ValueError(k)
    for k in ("low", "high"):
        v = p[k]
        if type(v) is not list or len(v) != 6 or any(type(x) is not int or not 0 <= x <= 100 for x in v) or not sum(v):
            raise ValueError(k)
    return p


@dataclass(frozen=True, eq=False)
class Review:
    key: str
    family: str
    group: str
    budget: int
    first: int
    total: int
    pilot_hits: int
    labels: tuple
    features: tuple
    static: int
    bm25: int

    @classmethod
    def read(cls, path, info):
        with path.open(encoding="utf-8", newline="") as stream:
            rows = sorted(csv.DictReader(stream), key=lambda x: x["work"])
        n = len(rows)
        first, budget = n // 10, n // 5
        if n != info["n"] or n < 100:
            raise ValueError(path)
        if len({r["work"] for r in rows}) != n:
            raise ValueError("Repeated work")
        for order in ("initial", "bm25"):
            if sorted(int(r[order]) for r in rows) != list(range(n)):
                raise ValueError("Incomplete ordering")
        seed = next(r for r in rows if int(r["initial"]) == 0)
        if int(seed["bm25"]) != 0 or int(seed["label"]) != 1:
            raise ValueError("Invalid seed")
        for r in rows:
            if int(r["initial"]) >= first and any(not 0 <= int(r[k]) <= 1000 for k in BASIS):
                raise ValueError("Invalid rank")
        labels = [int(r["label"]) for r in rows]
        if sum(labels) != info["positives"] or set(labels) - {0, 1} or sum(labels) < 4:
            raise ValueError("Bad labels")

        def hits(order, count):
            return sum(y for r, y in zip(rows, labels) if int(r[order]) < count) - 1

        tail = [r for r in rows if int(r["initial"]) >= first]
        return cls(path.stem, info["family"], info["group"], budget, first, sum(labels) - 1,
                   hits("initial", first), tuple(int(r["label"]) for r in tail),
                   tuple(tuple(int(r[k]) for k in BASIS) for r in tail),
                   hits("initial", budget), hits("bm25", budget))

    @lru_cache(maxsize=65536)
    def count(self, weights):
        a, b, c, d, e, f = weights
        values = [a*u + b*v + c*w + d*x + e*y + f*z for u, v, w, x, y, z in self.features]
        # Stable ties in ascending work ID. Only the evaluator consults remaining labels.
        order = sorted(range(len(values)), key=values.__getitem__, reverse=True)
        return self.pilot_hits + sum(self.labels[i] for i in order[:self.budget-self.first])

    def hits(self, p):
        if p == "static":
            return self.static
        if p == "bm25":
            return self.bm25
        key = "high" if self.pilot_hits >= p["cut"] else "low"
        return self.count(tuple(p[key]))


def primitive(i):
    weights = [int(i == j) for j in range(6)] if i < 6 else [1] * 6
    return dict(BASE, low=weights, high=weights)


def by_family(reviews, p):
    groups = {}
    for r in reviews:
        groups.setdefault(r.family, []).append(r.hits(p) / r.total)
    return {k: mean(v) for k, v in sorted(groups.items())}


def utility(reviews, p):
    return mean(by_family(reviews, p).values())


def decision(rule, gate, audit):
    """Gains are fractions of recall. Thresholds are integer basis points."""
    if gate * 10000 <= rule["gate"] + 1e-9:
        return "reject"
    score = rule["carry"] * gate + (100 - rule["carry"]) * audit
    return "accept" if score * 100 > rule["audit"] + 1e-9 else "rollback"


def mistake(action, delta):
    if abs(delta) < 1e-12:
        return "tie"
    if action == "accept":
        return "false_accept" if delta < 0 else "correct"
    if delta < 0:
        return "correct"
    return "false_reject" if action == "reject" else "false_rollback"


def advance(blocks, gen, parent, rule, candidate, error, arm):
    """All candidates are scored in shadow, including rejected and reverted ones."""
    if arm not in ARMS or (candidate is None) != bool(error):
        raise ValueError("Invalid trial state")
    result = dict(generation=gen, parent=parent, rule=rule, proposal=candidate, error=error)
    if candidate is None:
        return dict(result, action="failed", active=parent, next_rule=rule, event="missing")
    gains = {}
    for phase in ("gate", "audit", "feedback"):
        group = blocks[f"g{gen}-{phase}"]
        gains[phase] = utility(group, candidate) - utility(group, parent)
    action = decision(rule, gains["gate"], gains["audit"])
    event = mistake(action, gains["feedback"])
    # A rule cannot approve its own proposal. The next rule is always evaluated
    # offline, independent of whether the ranking change was retained.
    new = BASE if arm == "fixed" else candidate
    next_rule = {k: new[k] for k in ("gate", "audit", "carry")}
    feedback = blocks[f"g{gen}-feedback"]
    controls = [utility(feedback, primitive(i)) - utility(feedback, parent) for i in range(7)]
    return dict(result, gains=gains, controls=controls, action=action, event=event,
                active=candidate if action == "accept" else parent, next_rule=next_rule)
