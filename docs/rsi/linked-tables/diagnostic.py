"""Seven blocked rotations of the signed decision learner. No live model calls."""
from collections import Counter
from dataclasses import replace
from fractions import Fraction as Q
from pathlib import Path
import sys

from source import need
from links import key

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src"))
from agent.scientist.evidence_lab.offline_replay import State
from agent.scientist.evidence_lab.paired_review import (
    ADMISSION, Observation, combine,
)
from agent.scientist.evidence_lab.signed_review import REFERENCE, Series


ARMS = {"aligned": (False, False), "rotated": (True, False),
        "entry_aligned": (False, True), "entry_rotated": (True, True)}


def assignments(component):
    order = sorted(set(component), key=lambda x: key("linked-rotation-v1", str(x)))
    need(len(order) >= 14)
    index = {c: i % 7 for i, c in enumerate(order)}
    return [index[c] for c in component]


def case(i, group):
    (a, b), (c, d), (e, f) = [(w["scores"][0][0], w["scores"][1][0]) for w in group]
    need(all(type(x) is int and x in (0, 1) for x in (a, b, c, d, e, f)))
    return Observation(str(i), (Q(a), Q(-b)), Q(c-d), Q(e-f))


def rotate(batch):
    need(len(batch) >= 2)
    return tuple(replace(x, audit=y.audit) for x, y in zip(batch, batch[1:] + batch[:1]))


def fit(blocks, mismatch, freeze):
    # The caller supplies only the six non-evaluation blocks.
    need(len(blocks) == 6 and all(blocks))
    need(len({x.key for block in blocks for x in block}) == sum(map(len, blocks)))
    series = Series(freeze_keep=freeze)
    rules = [(REFERENCE, REFERENCE)]
    records = []
    for j in range(3):
        train, review = blocks[2*j:2*j+2]
        shifted = rotate(train)
        tick = 4*j
        pending = series.offer(shifted if mismatch else train, submitted=tick)
        series = pending.resolve(review, opened=tick+1, closed=tick+2, before=tick+3)
        event = series.supervisor.trace[-1]
        rules.append((event.submitted, event.active))
        records.append(dict(training=len(series.training), fresh=len(train), review=len(review),
                            equal_after_shift=sum(a.audit == b.audit for a, b in zip(train, shifted)),
                            submitted=event.submitted.to_data(), active=event.active.to_data(),
                            unchanged_offer=event.submitted == rules[-2][1],
                            decision=event.decision))
    return rules, records


def score(rule, rows):
    out = Counter({name: 0 for name in (
        "refuse", "retain", "withdraw", "gain", "forced_gain", "miss", "harm",
        "early_withdrawal", "late_retention", "oracle")})
    for row in rows:
        entry = State(rule).begin((row.signals,))
        trial = entry.trial((row.trial,))
        end = trial.finish((row.audit,)).history[0]
        out[{"R": "refuse", "A": "retain", "W": "withdraw"}[end.action]] += 1
        out["gain"] += int(2*end.gain)
        out["forced_gain"] += int(row.audit)*trial.forced[0]
        out["oracle"] += max(0, int(row.trial)+max(0, int(row.audit)))
        for name, cost in zip(("miss", "harm", "early_withdrawal", "late_retention"),
                              end.costs(hindsight=True), strict=True):
            need((2*cost).denominator == 1)
            out[name] += int(2*cost)
    need(out["oracle"] == sum(out[k] for k in ("gain", "miss", "harm", "early_withdrawal", "late_retention")))
    need(out["refuse"] + out["retain"] + out["withdraw"] == len(rows))
    return out


def ceiling(rows):
    # Hindsight, forced W2 only. Optimize a lookup per distinguishable cell.
    old, split, reduced = Counter(), Counter(), Counter()
    for r in rows:
        x, y = r.signals
        mean = (x+y+r.trial) / 3
        spread = abs(x-y) / 2
        scale = abs(mean) + spread or Q(1)
        old[mean / scale, spread / scale] += int(r.audit)
        split[x, y, r.trial] += int(r.audit)
        reduced[x+y, r.trial] += int(r.audit)
    def bound(data):
        return dict(gain=sum(max(0, x) for x in data.values()), cells=len(data))
    return dict(legacy=bound(old), separated=bound(split), signed=bound(reduced),
                perfect=sum(max(0, int(r.audit)) for r in rows))


def contrast_strength(batches, traces):
    """Check that changing row alignment also changed the sufficient statistics."""
    def cells(block):
        values = Counter()
        for r in block:
            values[int(sum(r.signals)), int(r.trial)] += int(r.audit)
        return values

    def same(a, b, field):
        return [sum(x[j][field] == y[j][field] for x, y in zip(traces[a], traces[b], strict=True))
                for j in range(3)]

    return dict(blocks_with_changed_totals=sum(cells(b) != cells(rotate(b)) for b in batches),
                unchanged_rows=sum(x.audit == y.audit for b in batches for x, y in zip(b, rotate(b))),
                comparisons={a: {k: same(a, b, k) for k in ("submitted", "active")}
                             for a, b in (("aligned", "rotated"), ("entry_aligned", "entry_rotated"))})


def diagnostic(data):
    if len(set(data["component"])) < 14:
        return dict(status="insufficient_components")
    folds = assignments(data["component"])
    rows = [case(i, g) for i, g in enumerate(data["groups"])]
    batches = [tuple(r for r, f in zip(rows, folds, strict=True) if f == k) for k in range(7)]
    base = sum(w["scores"][1][0] for g in data["groups"] for w in g[1:])
    audit_base = sum(g[2]["scores"][1][0] for g in data["groups"])
    totals = {}
    decisions = {}
    traces = {}
    for arm, flags in ARMS.items():
        by_stage = {name: [Counter() for _ in range(4)]
                    for name in ("submitted", "active", "initial_retention")}
        decisions[arm] = [Counter() for _ in range(3)]
        traces[arm] = []
        for k, test in enumerate(batches):
            ordered = [batches[(k+i) % 7] for i in range(1, 7)]
            need({r.key for r in test}.isdisjoint(r.key for b in ordered for r in b))
            rules, log = fit(ordered, *flags)
            traces[arm].append(log)
            for j, record in enumerate(log):
                decisions[arm][j][record["decision"]] += 1
            for g, (submitted, active) in enumerate(rules):
                replacement = combine(REFERENCE, active, ADMISSION)
                for stage, candidate in zip(by_stage, (submitted, active, replacement), strict=True):
                    by_stage[stage][g].update(score(candidate, test))
        totals[arm] = by_stage
    return dict(folds=folds, n=len(rows), ceiling=ceiling(rows),
                incumbent=base, audit_incumbent=audit_base, totals=totals,
                strength=contrast_strength(batches, traces), decisions=decisions, traces=traces)
