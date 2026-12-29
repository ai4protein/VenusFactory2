"""An offer can change later decisions, but never the gate acting on itself."""
from dataclasses import dataclass
from functools import lru_cache

from folds import AUDIT, SHRUNK, PER_ARTICLE, Selector, need, profile, signal
from agent.scientist.evidence_lab.reviewer_history import History, Version
from agent.scientist.evidence_lab.review_allocation import free, scores

INITIAL = Version(AUDIT, AUDIT)


def export(v):
    return dict(review=v.review.export(), gate=v.gate.export())


def version(record):
    return Version(Selector(record["review"]), Selector(record["gate"]))


@lru_cache(maxsize=300000)
def select(rule, x):
    return rule.choose(x)


class Panel:
    """One journal. No argument for terminal outcomes."""
    def __init__(self, records):
        self.unit = PER_ARTICLE * len(records)
        self.records = records
        self.cache = {}
        self.comparisons = {}

    def stats(self, reviewer):
        if reviewer not in self.cache:
            self.cache[reviewer] = profile(reviewer, self.records)
        return self.cache[reviewer]

    def inputs(self, base, offer, prior):
        key = base, offer, prior
        if key not in self.comparisons:
            prior_row = None if prior is None else self.stats(prior)
            self.comparisons[key] = signal(self.stats(base), self.stats(offer), prior_row, self.unit)
        return self.comparisons[key]

    def external(self, reviewer):
        return self.inputs(AUDIT, reviewer, SHRUNK)


@dataclass(frozen=True)
class State:
    # Ids are version positions in the proposal history. Zero is the initial pair.
    versions: tuple[Version, ...] = (INITIAL,)
    ids: tuple[int, ...] = (0,)
    native: History | None = History(INITIAL)


@dataclass(frozen=True)
class Move:
    status: str
    alternatives: tuple[int, int | None, int | None]
    chosen: int


def step(panel, state, offer, number, mode="native"):
    need(mode in ("native", "install", "audit", "shrunk"))
    current = state.versions[-1]
    before = state.versions[-2] if len(state.versions) > 1 else None
    prior = before.review if before else None
    x = panel.inputs(current.review, (offer or current).review, prior)
    repeat = offer is None or offer == current
    allowed = (state.ids[-1], number if offer and offer not in state.versions else None,
               state.ids[-2] if before and not repeat else None)
    if repeat:
        action = "failed" if offer is None else "repeat"
    elif mode == "install":
        action = "install" if allowed[1] is not None else "keep"
    else:
        gate = {"native": current.gate, "audit": AUDIT, "shrunk": SHRUNK}[mode]
        values = scores(gate, x)
        choice = free(tuple(v if i is not None else 0 for v, i in zip(values, allowed, strict=True)))
        action = ("keep", "install", "restore")[choice]
    versions, ids = state.versions, state.ids
    if action == "install":
        versions, ids = versions + (offer,), ids + (number,)
    elif action == "restore":
        versions, ids = versions[:-1], ids[:-1]
    check = None
    if mode == "native":
        need(action == state.native.choose(offer, x))
        check = state.native.revise(offer, x)
        need(check.current == versions[-1] and check.depth == len(ids)-1)
        need(check.previous == (versions[-2] if len(ids) > 1 else None))
    k = {"install": 1, "restore": 2}.get(action, 0)
    need(ids[-1] == allowed[k])
    return State(versions, ids, check), Move(action, allowed, k)


def trajectory(panel, offers, mode="native"):
    active = State()
    moves = []
    for n, offer in enumerate(offers, 1):
        active, move = step(panel, active, offer, n, mode)
        moves.append(move)
    return active, moves
