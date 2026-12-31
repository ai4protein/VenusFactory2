"""Two separate, reversible decisions per turn on anonymous shortlists.

A menu exposes immediate outcomes followed by a delayed observation.
There is no argument for target labels. The identical prefix is cached
across interventions without propagating counterfactual ranker changes.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src"))
from agent.scientist.evidence_lab import audit_policy as p, review_authority as a  # noqa: E402

MODES = ("native", "static", "latest", "greedy", "frozen", "coupled", "cumulative",
         "no_review_return", "no_rank_return", "probe", "fixed", "masked")
THREE = (0, 1, 2)
EMPTY = (0, 0)


def need(test, why="invalid decision episode"):
    if not test:
        raise ValueError(why)


def count(x, limit):
    return type(x) is int and 0 <= x <= limit


@dataclass(frozen=True, slots=True)
class Sheet:
    """Ten consecutive eight-position checks, each with two selected positions."""

    prior: int
    picks: tuple[int, ...]
    hits: tuple[int, ...]

    def __post_init__(self):
        need(count(self.prior, 1000))
        need(type(self.picks) is type(self.hits) is tuple and len(self.picks) == len(self.hits) == 10)
        need(all(count(mask, 255) and mask.bit_count() == 2 for mask in self.picks))
        need(all(count(z, 2) for z in self.hits))


@dataclass(frozen=True, slots=True)
class Step:
    turn: int
    ranks: tuple
    reviewers: tuple
    observation: a.Offer
    memory: tuple
    action: int
    later: tuple
    votes: tuple
    transfer: int
    install_score: tuple
    review_score: tuple

    def trace(self):
        return (self.turn, self.ranks, self.reviewers, self.observation.now, self.observation.prior,
                self.observation.overlap, self.observation.history, self.memory, self.action,
                self.later, self.votes, self.transfer, self.install_score, self.review_score)


def choose(scores, block_return=False):
    return max((i for i in THREE if scores[i] is not None and not (block_return and i == 2)),
               key=lambda i: (scores[i], -i))


def alternatives(stack, offer):
    return stack[-1], offer, (stack[-2] if len(stack) > 1 else None)


def evidence(t, menu, sheets):
    """Immediate question and previous delayed questions. Never the current delayed one."""
    k = 2 * (t - 1)
    items = tuple(sheets[j] if j is not None else None for j in menu)

    def apply(fn):
        return tuple(None if x is None else fn(x) for x in items)

    return a.Offer(t, apply(lambda x: x.hits[k]), apply(lambda x: x.prior),
                   apply(lambda x: (items[0].picks[k] & x.picks[k]).bit_count()),
                   tuple(apply(lambda x: x.hits[j]) for j in range(1, k, 2)))


def ranking_scores(rule, views, memory):
    values = [0, None, None]
    for j in views:
        poly = rule.install if j == 1 else rule.restore
        values[j] = poly.score(p.memory_view(views, memory, j))
    return tuple(values)


def reviewer_scores(rule, histories, mode):
    values = [0, None, None]
    for j in (1, 2):
        if histories[j] is None:
            continue
        if mode == "cumulative":
            values[j] = sum(v.chosen - u.chosen for u, v in zip(histories[0], histories[j], strict=True))
        else:
            compare = a.comparison(histories[0], histories[j], return_to=j == 2,
                                   rival=histories[3 - j] is not None)
            values[j] = rule.probe.score(compare)
    return tuple(values)


class Episode:
    """Evaluate multiple review policies on a single immutable five-offer schedule."""

    def __init__(self, menu, sheets):
        need(type(menu) is tuple and type(sheets) is tuple and 2 <= len(menu) == len(sheets) <= 6)
        need(menu[0] == p.INITIAL)
        need(all((r is None and s is None) or (type(r) is p.Rule and type(s) is Sheet)
                 for r, s in zip(menu, sheets, strict=True)))
        for i, first in enumerate(sheets):
            for j, other in enumerate(sheets[:i]):
                if first is None or other is None:
                    continue
                if menu[i].rank == menu[j].rank:
                    need(first == other, "equal ranking, inconsistent evidence")
                need(all(abs(x - y) <= 2 - (u & v).bit_count()
                         for x, y, u, v in zip(first.hits, other.hits, first.picks, other.picks, strict=True)))
        self.menu, self.sheets = menu, sheets
        self.events, self.histories, self.scores = {}, {}, {}

    def event(self, t, slots, mask):
        key = (t, slots, mask)
        if key not in self.events:
            event = evidence(t, slots, self.sheets)
            if mask:
                event = a.Offer(t, event.now, event.prior, event.overlap, ())
            self.events[key] = event, event.features()
        return self.events[key]

    def delayed(self, t, slots):
        return tuple(None if j is None else self.sheets[j].hits[2 * t - 1] for j in slots)

    def past(self, rule, prefix, mask, veto=False):
        # Reconstruct the reviewer's own votes on earlier factual menus.
        if not prefix or mask:
            return EMPTY, ()
        key = (rule.install, rule.restore, rule.update, prefix, veto)
        if key not in self.histories:
            slots, t = prefix[-1], len(prefix)
            _, view = self.event(t, slots, False)
            state, closed = self.past(rule, prefix[:-1], False, veto)
            choice = choose(ranking_scores(rule, view, state), veto)
            row = a.Closed(t, choice, self.delayed(t, slots))
            self.histories[key] = a.learner_step(rule, view, state, row), (*closed, row)
        return self.histories[key]

    def run(self, mode="native", intervention=None, *, details=False):
        need(mode in MODES and type(details) is bool)
        if mode in ("probe", "fixed", "masked"):
            need(type(intervention) is p.Rule)
        else:
            need(intervention is None)
        ranking = authority = (0,)
        prefix, actions, records = (), [], []
        mask = mode == "masked"
        veto = mode == "no_rank_return"
        held = mode in ("fixed", "masked")
        for t, offer in enumerate(self.menu[1:], 1):
            idx = None if offer is None else t
            choices = alternatives(ranking, idx)
            seats = alternatives(authority, idx)
            voter = intervention if held else self.menu[seats[0]]
            check, view = self.event(t, choices, mask)
            memory, _ = self.past(voter, prefix, mask, veto)
            values = ranking_scores(voter, view, memory)
            action = choose(values, veto)
            if mode == "greedy":
                action = choose(check.now)
            elif mode == "latest":
                action = int(idx is not None)
            elif mode == "static":
                action = 0
            ranking = p.transition(ranking, idx, action)
            prefix = (*prefix, choices)
            # Only now can any reviewer see the delayed hits on this comparison.
            control = (0, None, None)
            votes = (action, None, None)
            transfer = 0
            if mode == "coupled":
                transfer = action
            elif mode in ("native", "no_rank_return", "no_review_return", "probe", "cumulative"):
                histories = tuple(None if i is None else self.past(self.menu[i], prefix, False, veto)[1]
                                  for i in seats)
                votes = tuple(None if seq is None else seq[-1].choice for seq in histories)
                need(votes[0] == action)
                controller = intervention if mode == "probe" else voter
                key = (prefix, seats, veto, mode == "cumulative", controller.probe)
                if key not in self.scores:
                    self.scores[key] = reviewer_scores(controller, histories, mode)
                control = self.scores[key]
                transfer = choose(control, mode == "no_review_return")
            authority = p.transition(authority, idx, transfer)
            if details:
                records.append(Step(t, choices, seats, check, memory, action, self.delayed(t, choices),
                                    votes, transfer, values, control))
            actions.append((action, transfer))
        return tuple(actions), tuple(records)
