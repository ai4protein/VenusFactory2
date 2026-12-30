"""Reference controller and journal-level decision trace. No terminal scoring."""
from dataclasses import dataclass
from typing import NamedTuple

import rank_data as data
from rank_data import need, p


@dataclass(frozen=True, slots=True)
class Condition:
    query: str = "learned"
    delayed: str = "aligned"
    gate: str = "self"

    def __post_init__(self):
        need(self.query in ("learned", "first", "fixed"))
        need(self.delayed in ("aligned", "shift", "empty"))
        need(self.gate in ("self", "start", "accept", "keep", "audit", "prior", "no_return"))


class Step(NamedTuple):
    # Negative method numbers encode absent actions. Rank zero is never observed.
    authority: int
    keep: int
    install: int
    restore: int
    question: int
    before0: int
    before1: int
    before2: int
    action: int
    delayed0: int
    delayed1: int
    delayed2: int
    install_memory: int
    restore_memory: int

    def methods(self):
        return self[1:4]

    def choice(self):
        return self.methods()[self.action]

    def observed(self):
        return tuple(p.RECIPROCAL[v] if v else None for v in self[5:8])

    def subsequent(self):
        return tuple(p.RECIPROCAL[v] if v else None for v in self[9:12])


@dataclass(frozen=True, slots=True)
class Detail:
    step: Step
    view: dict


def programs(offers):
    """A missing attempt consumes its turn and leaves the previous valid draft in place."""
    need(1 <= len(offers) <= 5 and all(r is None or type(r) is p.Rule for r in offers))
    drafts = [p.INITIAL]
    for obj in offers:
        drafts.append(obj if obj is not None else drafts[-1])
    return tuple(drafts)


def visible(orders, selected):
    return tuple(tuple(map(int, v[selected])) if v is not None else None for v in orders)


def compare(methods, bank, j, query, delayed, side):
    """Only one indexed query is read. No label is used for ranking an audit pool."""
    if side == "audit":
        truth = bank.immediate(j, query)
        predictions = bank.audit
    else:
        need(side == "delay")
        truth = bank.response(j, delayed)
        predictions = bank.delayed
        query = delayed-1
    return tuple(int(predictions(m)[j, query, truth]) if m is not None else 0 for m in methods)


def rr(ranks):
    return tuple(p.RECIPROCAL[i] if i else None for i in ranks)


def controller(mode, draft):
    return p.INITIAL if mode.gate == "start" else draft


def choose(mode, decision, obs, priors, view, state):
    if mode.gate == "accept":
        return int(1 in view)
    if mode.gate == "keep":
        return 0
    if mode.gate in ("prior", "audit"):
        z = priors if mode.gate == "prior" else obs
        return max((k for k in range(3) if z[k] is not None), key=z.__getitem__)
    if mode.gate == "no_return":
        view = {i: row for i, row in view.items() if i == 1}
    return p.choose(decision, view, state)


def inspect(mode, judge, orders, remaining):
    pool = {q: visible(orders, q) for q in sorted(remaining)}
    if mode.query == "first":
        first = min(pool)
        measurements = [p.inspect_orders(v) for v in pool.values()]
        rates = tuple(p.scaled(sum(m[k] for m in measurements), len(measurements)*p.UNIT)
                      for k in ("t", "u"))
        return first, measurements[0], rates
    probe = p.INITIAL if mode.query == "fixed" else judge
    return p.inspect_pool(probe, pool)


def assigned(offers, family, stream, stack, turn, current):
    if stream is not None:
        # A scheduled, exogenous series independent of the decisions being evaluated.
        return current, (stream[turn-1], stream[turn], -1 if turn == 1 else stream[turn-2])
    new = offers[turn-1]
    active = stack[-1]
    slot = turn if new is not None and new != family[active] else -1
    return active, (active, slot, stack[-2] if len(stack) > 1 else -1)


def simulate(ref, bank, namespace, journal, offers, mode, common, current=None):
    """Use only earlier observations when rebuilding state, including after a restoration."""
    need(type(ref) is data.Reference and type(bank) is data.Support)
    need(type(journal) is int and 0 <= journal < bank.n)
    family = programs(offers)
    if common:
        current = len(offers) if current is None else current
        need(type(current) is int and 0 <= current <= len(offers))
        stream = data.fixed_order(namespace, journal)
        ranks = ref.fixed
        horizon = 5
    else:
        need(current is None)
        stream = None
        ranks = tuple(r.rank for r in family)
        horizon = len(offers)
    stack = (0,)
    remaining = set(range(bank.pool))
    past = []
    trace = []
    for turn in range(1, horizon+1):
        auth, ids = assigned(offers, family, stream, stack, turn, current)
        judge = controller(mode, family[auth])
        methods = tuple(ranks[k] if k != -1 else None for k in ids)
        orders = tuple(bank.audit(m)[journal] if m is not None else None for m in methods)
        priors = tuple(ref.prior(m) if m is not None else None for m in methods)
        q, features, rates = inspect(mode, judge, orders, remaining)
        remaining.remove(q)
        before = compare(methods, bank, journal, q, turn, "audit")
        view = p.before(turn, rr(before), priors, features, rates)
        state = (0, 0) if mode.delayed == "empty" else p.relearn(judge, past)
        action = choose(mode, judge, rr(before), priors, view, state)
        need(ids[action] != -1)
        if not common:
            stack = p.transition(stack, ids[1] if ids[1] >= 0 else None, action)
            need(stack[-1] == ids[action])
        source = (journal+1) % bank.n if mode.delayed == "shift" else journal
        late = compare(methods, bank, source, None, turn, "delay")
        past.append((view, action, rr(late)))
        step = Step(auth, *ids, q, *before, action, *late, *state)
        trace.append(Detail(step, view))
    need(len({row.step.question for row in trace}) == len(trace) == horizon)
    return trace
