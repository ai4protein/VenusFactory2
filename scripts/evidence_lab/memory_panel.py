"""Common comparisons for the offline decision-memory study. Integer ranking arithmetic."""
from __future__ import annotations

from collections import defaultdict
from fractions import Fraction
from hashlib import sha256
from itertools import permutations

from . import run_feedback as runner
from agent.scientist.evidence_lab import decision_memory as dm


def key(s):
    return sha256(s.encode()).digest()


class Panel:
    """Top-ten utility in basis points. The item sequence is the frozen tie order."""

    def __init__(self, rows, *, source, strict=False):
        if source not in ("historical", "expert") or strict and source != "expert":
            raise ValueError("Unknown task")
        self.expert = source == "expert"
        self.families = defaultdict(list)
        self.cache = {}
        seen = set()
        for row in rows:
            topic, family = row["topic"], row["family"]
            if not topic or not family or topic in seen:
                raise ValueError("Missing or repeated task")
            seen.add(topic)
            items = row["items"]
            n = len(items)
            if not (20 <= n <= 60 if self.expert else n == 200):
                raise ValueError("Unexpected pool size")
            if any(len(v) != (7 if self.expert else 6) or any(type(x) != int for x in v)
                   for v in items):
                raise ValueError("Invalid numeric record")
            if any(sorted(v[i] for v in items) != list(range(1, n+1)) for i in range(5)):
                raise ValueError("Not a permutation")
            if any(not (0 <= v[6] <= v[5] <= 10000 if self.expert else 0 <= v[5] <= 10000)
                   for v in items):
                raise ValueError("Credit out of bounds")
            self.families[family].append([(*(10**9//(60+x) for x in v[:5]), v[6 if strict else 5])
                                          for v in items])
        if not seen:
            raise ValueError("Empty panel")

    def score(self, family, weights):
        k = family, tuple(weights)
        if k not in self.cache:
            a, b, c, d, e = weights
            scores = []
            for items in self.families[family]:
                top = sorted(items, key=lambda v: a*v[0]+b*v[1]+c*v[2]+d*v[3]+e*v[4], reverse=True)[:10]
                if self.expert:
                    scores.append(sum(v[-1] for v in top))
                else:
                    scores.append(10000*len({v[-1] for v in top}-{0}))
            self.cache[k] = round(Fraction(sum(scores), 10*len(scores)))
        return self.cache[k]

    def average(self, names, weights):
        return Fraction(sum(self.score(n, weights) for n in names), len(names))

    def common(self, group, anchor, menu):
        """One triple contributes six repeated, ordered comparisons per challenger."""
        by_role = [[self.score(n, w)-self.score(n, anchor) for w in menu] for n in group]
        return [list(zip(*order, strict=True)) for order in permutations(by_role, 3)]


def chunks(keys, label):
    order = sorted(keys, key=lambda k: key(f"vf-memory|{label}|{k}"))
    used = len(order)//3*3
    return [order[i:i+3] for i in range(0, used, 3)], order[used:]


def train_design(panel, chains):
    ordered = sorted(panel.families, key=lambda f: key("vf-anchor|"+f))
    if panel.expert or len(ordered) != 570:
        raise ValueError("Historical families required")
    calibration, learning = ordered[:60], ordered[60:]
    gains = [panel.average(calibration, w) for w in dm.BANK]
    anchor = dm.BANK[gains.index(max(gains))]
    menu = [w for w in dm.BANK if w != anchor]
    trios = {str(c): chunks(learning, c)[0] for c in chains}
    return dict(anchor=anchor, menu=menu, calibration=calibration, trios=trios,
                reference_means=[float(x) for x in gains])


def prepare(panel, design, chain):
    groups = design["trios"][str(chain)]
    evidence = [[comparison for g in groups[b::15] for comparison in
                 panel.common(g, design["anchor"], design["menu"])] for b in range(15)]
    names = [[f for g in groups[b::15] for f in g] for b in range(15)]
    return evidence, names


def baseline(history, menu, anchor):
    rule = dm.gate.empirical(history)
    if not history:
        return dict(rule=rule, weights=anchor)
    totals = [sum(triple[j][2] for b in history for triple in b) for j in range(len(menu))]
    w = menu[totals.index(max(totals))] if max(totals) > 0 else anchor
    return dict(rule=rule, weights=w)
