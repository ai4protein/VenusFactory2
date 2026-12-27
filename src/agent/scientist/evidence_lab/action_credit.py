"""Offline changes to an incumbent judge using audited historical decisions.

An updater adds bounded expression scores to the incumbent's two scores.
History includes counterfactual trial data even for rejected offers.
"""
from dataclasses import dataclass
import json

import numpy as np

from . import revision_rule as r

TERMS = frozenset({"entry_value", "missed", "harmful", "premature", "kept_loss",
                   "continuation", "admitted", "miss_terminal", "bad_terminal",
                   "refused", "withdrawn", "accepted", "advance"})
STATS = TERMS | {"ess", "n", "observed", "parent"}
FIELDS = dict(trial_weight=r.FIELDS["trial_weight"], keep_weight=r.FIELDS["keep_weight"],
              trial_delta=r.A | STATS, keep_delta=r.B | STATS)
PARENTS = ("original", "cautious", "permissive")
IDENTITY = '{"trial_weight":1,"keep_weight":1,"trial_delta":0,"keep_delta":0}'
SIGNED = json.dumps(dict(
    trial_weight="same_a", keep_weight=["mul", "same_a", "same_b"],
    trial_delta=["div", "entry_value", 16],
    keep_delta=["div", "continuation", 4]), separators=(",", ":"))


def parse(text):
    if type(text) is not str or not 0 < len(text) <= 8000:
        raise ValueError("Expected a short formula")
    try:
        program = json.loads(text, object_pairs_hook=r.unique)
    except RecursionError as exc:
        raise ValueError("Excessive nesting") from exc
    if type(program) is not dict or set(program) != set(FIELDS):
        raise ValueError("Expected exactly two weights and two score changes")
    for key, names in FIELDS.items():
        if r.s._size(program[key], names, 1) > r.s.MAX_NODES:
            raise ValueError("Expression too large")
    return program


def _margin(parent, a, s, b=None, t=None):
    if parent == "original":
        return a if b is None else a+b
    if parent == "cautious":
        return a-s/2 if b is None else b-t/2
    if parent == "permissive":
        return a+s/2 if b is None else b
    raise ValueError("Unknown parent")


def _starting(parent, offers):
    a, s = r._pair_data([x.a for x in offers])
    b, t = r._pair_data([x.b for x in offers])
    entered = _margin(parent, a, s) > 0
    # Historical outcomes exist for both actions, even after a refusal.
    would_keep = _margin(parent, a, s, b, t) > 0
    return np.where(entered, np.where(would_keep, "A", "W"), "R"), would_keep


def costs(actions, b, c, would_keep):
    """Integer sums of pairs. Every column is in quarter-billionths of loss."""
    if (any(type(v) is not np.ndarray or v.ndim != 1 or v.shape != actions.shape
            for v in (actions, b, c, would_keep)) or actions.dtype.kind != "U"
            or would_keep.dtype != np.bool_
            or any(x.dtype != np.int64 or (x < -20*r.s.SCALE).any()
                   or (x > 20*r.s.SCALE).any() for x in (b, c))
            or not np.isin(actions, ("R", "A", "W")).all()):
        raise ValueError("Expected matched actions, bounded integer sums and boolean decisions")
    trial = actions != "R"
    keep = actions == "A"
    if (trial & (keep != would_keep)).any():
        raise ValueError("Continuation disagrees with the observed action")
    q = b + np.maximum(c, 0)
    return dict(
        entry_value=b + c*would_keep,
        missed=(~trial)*np.maximum(q, 0),
        harmful=trial*np.maximum(-q, 0),
        premature=(actions == "W")*np.maximum(c, 0),
        kept_loss=keep*np.maximum(-c, 0),
        continuation=c, admitted=trial.astype(int),
        miss_terminal=(~keep)*np.maximum(c, 0),
        bad_terminal=keep*np.maximum(-c, 0),
        refused=(~trial).astype(int), withdrawn=(actions == "W").astype(int),
        accepted=keep.astype(int), advance=would_keep.astype(int))


def history(parent, offers, outcomes):
    """Recover all parent votes independently. Never use a fitted child's actions."""
    offers = tuple(offers)
    if type(parent) is not str or parent not in PARENTS:
        raise ValueError("Unknown starting rule")
    if not offers or len(offers) > r.MAX_HISTORY or r._identities(offers)[0] != set(outcomes):
        raise ValueError("Incomplete history")
    actions, _ = _starting(parent, offers)
    return tuple(r.Feedback(o, str(action), outcomes[o.key])
                 for o, action in zip(offers, actions, strict=True))


def _terms(parent, records):
    offers = tuple(x.offer for x in records)
    actions, keep = _starting(parent, offers)
    if actions.tolist() != [x.action for x in records]:
        raise ValueError("Feedback from another starting judge")
    previous, _ = r._history(records)
    b = np.asarray([sum(x.b) for x in offers], dtype=np.int64)
    c = np.asarray([sum(x.c) for x in records], dtype=np.int64)
    totals = costs(actions, b, c, keep)
    for key in TERMS - {"admitted", "refused", "withdrawn", "accepted", "advance"}:
        totals[key] = totals[key]/200_000.
    return previous, totals


@dataclass(frozen=True)
class Update:
    parent: str
    formula: str
    records: tuple[r.Feedback, ...] | None

    def __post_init__(self):
        if type(self.parent) is not str or self.parent not in PARENTS:
            raise ValueError("Unknown starting rule")
        parse(self.formula)
        if self.records is not None:
            if (type(self.records) is not tuple or not 0 < len(self.records) <= r.MAX_HISTORY
                    or any(type(x) is not r.Feedback for x in self.records)):
                raise ValueError("Invalid history")
            r._identities(x.offer for x in self.records)
            _terms(self.parent, self.records)


def _actions(parent, formula, offers, past, totals):
    def decide(stage, current, margin):
        score = ["add", "parent", formula[stage+"_delta"]]
        spec = {stage: score, stage+"_weight": formula[stage+"_weight"]}
        return r._decision(stage, spec, dict(current, parent=margin), past, totals)

    a, s = r._pair_data([o.a for o in offers])
    enter = decide("trial", dict(a=a, s=s), _margin(parent, a, s))
    result = np.full(len(offers), "R", dtype="U1")
    if enter.any():
        b, t = r._pair_data([offers[i].b for i in np.flatnonzero(enter)])
        a, s = a[enter], s[enter]
        keep = decide("keep", dict(a=a, s=s, b=b, t=t), _margin(parent, a, s, b, t))
        result[enter] = np.where(keep, "A", "W")
    return result.tolist()


def votes(update, offers):
    """Return actions on fresh offers without accepting terminal results."""
    if type(update) is not Update:
        raise ValueError("Missing validated update")
    offers = tuple(offers)
    if not offers:
        raise ValueError("Empty scoring batch")
    records = update.records or ()
    used = r._identities(x.offer for x in records)
    if any(x & y for x, y in zip(used, r._identities(offers), strict=True)):
        raise ValueError("Shared proposal, source, journal or key")
    formula = parse(update.formula)
    past, totals = _terms(update.parent, records)
    result = []
    for start in range(0, len(offers), r.BATCH):
        result.extend(_actions(update.parent, formula, offers[start:start+r.BATCH], past, totals))
    return tuple(result)
