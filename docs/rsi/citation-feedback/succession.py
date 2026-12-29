"""Separate decisions over methods from decisions over programs. Numerical evidence only."""

from dataclasses import dataclass
from functools import lru_cache

from controls import REFERENCE
from transport import need
from trial import ACTION, INITIAL, PRIMARY, Lineage, Program, Question, offers, values

GOVERNORS = ("active", "stale", "other", "audit", "margin", "always", "no_return", "fixed")


def dossiers(questions, predictions, seen):
    """For each journal, audit one fixed rule on each of four distinct B1 anchors."""
    need(questions.keys() == predictions.keys() == seen.keys())
    return {j: values(qs, predictions[j], seen[j][2]) for j, qs in questions.items()}


def common(questions, policies, seen, slate=PRIMARY, source="fresh"):
    """An entirely common panel of stable, predeclared decisions. No submitted gate sets its own exam."""
    need(source in ("fresh", "stale"))
    scores = [dossiers(questions, policies[k], seen) for k in REFERENCE]
    out = {}
    for j in questions:
        before = tuple(s[j][0] for s in scores)
        after = tuple(s[j][1 if source == "fresh" else 0] for s in scores)
        out[j] = offers(j, before, after, slate)
    return out


@lru_cache(maxsize=32768)
def _pick(program, q):
    s = program.approve(q)
    return s.index(max(s))


def apply_gate(program, questions):
    return {j: tuple(_pick(program, q) for q in qs) for j, qs in questions.items()}


def drafts(proposals):
    active = [INITIAL]
    for v in proposals:
        need(v is None or type(v) is Program)
        active.append(v or active[-1])
    return tuple(active)


def evidence(unit, stack, proposal, records, source):
    """Compare at the incumbent's original installation anchor and at the next audit."""
    actor, p = stack.current
    if proposal is None or proposal == p:
        return None
    arrival = stack.turn + 1
    ids = (actor, arrival) + (() if stack.previous is None else (stack.previous[0],))
    now = 0 if source == "stale" else stack.turn
    before = 0 if source == "stale" else max(0, actor - 1)

    def view(k):
        return tuple(records[v][k] for v in ids)

    return Question(unit, arrival, ids, view(before), view(now))


def fixed(stack, proposal, q, strategy):
    """Counterfactual path on the identical offers, with its own installation history."""
    need(strategy in ("audit", "margin", "always", "no_return", "fixed"))
    if q is None:
        return stack.consider(proposal, None)
    available = all(x != proposal for _, x in stack.versions)
    scores = [0]
    for k in range(1, len(q.methods)):
        _, d, s = q.view(k)[:3]
        if k == 1 and not available:
            scores.append(None)
        elif strategy == "always":
            scores.append(int(k == 1))
        elif strategy == "fixed" or (strategy == "no_return" and k == 2):
            scores.append(0)
        else:
            scores.append(d - s if strategy == "margin" else d)
    action = max((k for k, x in enumerate(scores) if x is not None), key=lambda k: scores[k])
    stack2 = stack.versions
    if action == 1:
        stack2 = (*stack2, (stack.turn + 1, proposal))
    elif action == 2:
        stack2 = stack2[:-1]
    return Lineage(stack2, stack.turn + 1, q.unit), ACTION[action], tuple(scores)


@dataclass(frozen=True)
class Review:
    actor: int
    previous: int | None
    action: str
    after: int
    scores: tuple | None

    @property
    def available(self):
        return (
            () if self.scores is None else tuple(k for k, x in enumerate(self.scores) if x is not None)
        )


def govern(unit, proposals, records, strategy="active", foreign=None):
    """Log actual predecessor identity, active reviewer, forced keeps, scores, and result of each turn."""
    need(strategy in GOVERNORS and (foreign is not None) == (strategy == "other"))
    need(len(records) == len(proposals) + 1 <= 5)
    if strategy == "other":
        records = foreign
        need(len(records) == len(proposals) + 1)
    chain = Lineage.start(INITIAL)
    history = []
    for proposal in proposals:
        q = evidence(unit, chain, proposal, records, strategy)
        if strategy in ("active", "stale", "other"):
            following, status, scores = chain.consider(proposal, q)
        else:
            following, status, scores = fixed(chain, proposal, q, strategy)
        prior = chain.previous
        history.append(
            Review(
                chain.current[0],
                None if prior is None else prior[0],
                status,
                following.current[0],
                scores,
            )
        )
        chain = following
    return tuple(history)
