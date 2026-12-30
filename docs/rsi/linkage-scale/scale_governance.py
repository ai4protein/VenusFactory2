"""Blind approval paths over already computed numerical anchors. No terminal data."""

from dataclasses import dataclass
import scale_cohort  # noqa: F401 - resolve inherited implementation
from experience import ARMS
import succession as s
from transport import need
from trial import ACTION, INITIAL, Lineage, Program, Question

PATHS = (*s.GOVERNORS, "suppressed")
LOCAL = ("fixed", "always", "audit", "margin", "suppressed")
MODES = ("fresh", "origin", "other")


def option(stack, submission, question, judge, suppress=False):
    """Change only the approval rule. Mask unavailable offers after scoring."""
    if question is None:
        return stack.consider(submission, None)
    need(type(judge) is Program and type(submission) is Program)
    actor, current = stack.current
    need(submission != current and stack.unit in (None, question.unit))
    turn = stack.turn + 1
    previous = stack.previous
    ids = (actor, turn) + (() if previous is None else (previous[0],))
    need(question.slot == turn and question.methods == ids)
    if previous and previous[1] == submission:
        need(all(v[1] == v[2] for v in (question.origin, question.audit)))
    ratings = list(judge.approve(question))
    if any(p == submission for _, p in stack.versions):
        ratings[1] = None
    allowed = [i for i, x in enumerate(ratings) if x is not None and (not suppress or i != 2)]
    selected = max(allowed, key=ratings.__getitem__)
    following = stack.versions
    if selected == 1:
        following += ((turn, submission),)
    elif selected == 2:
        following = following[:-1]
    return Lineage(following, turn, question.unit), ACTION[selected], tuple(ratings)


def step(stack, offer, q, mode="active"):
    if mode == "suppressed":
        return option(stack, offer, q, stack.current[1], suppress=True)
    if mode in ("active", "other", "stale"):
        return stack.consider(offer, q)
    return s.fixed(stack, offer, q, mode)


def review(stack, result):
    following, tag, scores = result
    old = stack.previous
    return s.Review(
        stack.current[0], None if old is None else old[0], tag, following.current[0], scores
    )


@dataclass(frozen=True)
class Path:
    decisions: tuple
    before_last: Lineage


def path(unit, offers, cards, mode="active"):
    """Apply the registered path rules over four or five submission slots."""
    need(mode in PATHS and len(offers) in (4, 5))
    need(len(cards) == len(offers) + 1)
    need(all(len(record) == len(offers) for record in cards))
    stack = Lineage.start(INITIAL)
    history = []
    for offer in offers:
        prior = stack
        q = s.evidence(unit, prior, offer, cards, mode)
        result = step(prior, offer, q, mode)
        history.append(review(prior, result))
        stack = result[0]
    return Path(tuple(history), prior)


def local_question(unit, stack, offer, cards, donor, mode):
    """Keep origin, offers, and beneficiaries fixed for fifth-anchor sensitivity."""
    need(mode in MODES and stack.turn == 4 and len(cards) == len(donor) == 6)
    q = s.evidence(unit, stack, offer, cards, "active")
    if mode == "fresh" or q is None:
        return q
    audit = q.origin if mode == "origin" else tuple(donor[k][4] for k in q.methods)
    return Question(q.unit, q.slot, q.methods, q.origin, audit)


def fifth(unit, offers, cards, donor, native, judges, source, mode="fresh"):
    """Evaluate the same fifth decision under all six forced judges."""
    need(len(offers) == 5 and len(native.decisions) == 5)
    need(source in ARMS and judges.keys() == set(ARMS))
    stack = native.before_last
    proposal = offers[-1]
    q = local_question(unit, stack, proposal, cards, donor, mode)
    actual = review(stack, step(stack, proposal, q))
    if mode == "fresh":
        need(actual == native.decisions[-1])
    observations = {}
    equivalent = {}
    for arm in ARMS:
        need(len(judges[arm]) == 2)
        pair = []
        for version in judges[arm]:
            outcome = review(stack, option(stack, proposal, q, version))
            need(outcome.available == actual.available)
            expr = version.trees[4]
            need(outcome == equivalent.setdefault(expr, outcome))
            pair.append(outcome)
        observations[arm] = tuple(pair)
    if actual.actor == 4:
        need(judges[source][1] == stack.current[1])
        need(observations[source][1] == actual)
    targets = {name: review(stack, step(stack, proposal, q, name)) for name in LOCAL}
    return dict(native=actual, forced=observations, controls=targets)


def authority(item, source):
    """Pre-outcome quantities. The bound is per opportunity on the full scale."""
    active = item["native"]
    need(source in ARMS)
    exposed = int(active.actor == 4)
    differs = {k: int(u.action != v.action) for k, (u, v) in item["forced"].items()}
    if not active.scores or len(active.available) <= 1:
        need(not any(differs.values()))
    if exposed:
        need(item["forced"][source][1] == active)
    return dict(
        exposed=exposed,
        legal=int(len(active.available) > 1),
        restore=int(2 in active.available),
        differs=differs,
        bound=exposed * differs[source],
    )
