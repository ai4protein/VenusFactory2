"""Common factual menus and changing authority. No target matches accepted."""
from dataclasses import dataclass
from functools import lru_cache

from literature_http import need
import edit_contrasts as c
import teaching as t
from decision_trace import Episode, choose, ranking_scores
from sealed_routes import code
from shortlists import Document, Marked, Ridge, support, shortlist

SCHEMES = ("native", *c.BASELINES[:8], "fixed")


@dataclass(frozen=True, slots=True)
class Block:
    common: tuple
    paired: tuple

    def __post_init__(self):
        need(type(self.common) is tuple and len(self.common) == 6 and self.common[0] == t.p.INITIAL)
        need(all(type(r) is t.p.Rule for r in self.common))
        need(all(r.export() | {"rank": t.p.INITIAL.rank.encode()} == t.p.INITIAL.export()
                 for r in self.common))
        need(type(self.paired) is tuple and len(self.paired) == len(c.ARMS))
        for item in self.paired:
            need(type(item) is tuple and len(item) == 2)
            need(all(z is None or type(z) is t.p.Rule for z in item))

    def available(self, index):
        x, y = self.paired[index]
        return x or t.p.INITIAL, y or x or t.p.INITIAL

    def menu(self, index):
        x, y = self.paired[index]
        a, b, _, d, _, f = self.common
        return a, b, x, d, y, f


def blocks(programs, assignments):
    by = {(row["block"], row["arm"]): row["edits"] for row in assignments}
    need(len(by) == len(assignments) == 108)
    result = []
    for b in t.BLOCKS:
        pairs = []
        for name in c.ARMS:
            pair = tuple(t.p.Rule.parse(z) if z else None for z in by[b, name])
            need([v.export() if v else None for v in pair] == by[b, name])
            pairs.append(pair)
        result.append(Block(t.offers(programs, b), tuple(pairs)))
    return tuple(result)


def assign(episode, menus, rule, blind):
    """Hypothetical votes with credit from one's own decisions on fixed factual menus."""
    result = []
    for k, seats in enumerate(menus):
        state, _ = episode.past(rule, menus[:k], blind)
        _, views = episode.event(k + 1, seats, blind)
        result.append(choose(ranking_scores(rule, views, state)))
    return tuple(result)


def active(episode, last):
    policies = {}
    for scheme in SCHEMES:
        _, rows = episode.run(scheme, last if scheme == "fixed" else None, details=True)
        policies[scheme] = code(rows)
        if scheme == "native":
            traces = tuple(v.trace() for v in rows)
            review = []
            prefix = ()
            for k, row in enumerate(rows):
                prefix = (*prefix, row.ranks)
                if k:
                    candidates = rows[k - 1].reviewers
                    votes = tuple(None if i is None else episode.past(episode.menu[i], prefix, False)[1][-1].choice
                                  for i in candidates)
                    need(votes[rows[k - 1].transfer] == row.action)
                    review.append(votes)
    return dict(routes=policies, trace=traces, next_choice=review)


class Evaluation:
    def __init__(self, docs, controls):
        t.lists.fit_set(docs)
        need(len(controls) == 2 and all(type(k) is Ridge for k in controls))
        need(not controls[0].quadratic and controls[1].quadratic)
        self.prior = lru_cache(maxsize=240)(lambda r: t.lists.prior(r, docs))
        self.controls = controls

    def evaluate(self, block, first, second):
        need(type(first) is Marked and type(second) is Document and type(block) is Block)
        ranks = {r.rank for r in block.common}
        ranks.update(r.rank for pair in block.paired for r in pair if r is not None)
        moves = {r: shortlist(r, second) for r in ranks}
        checks = {r: support(r, first, self.prior(r)) for r in ranks}

        def start(menu):
            return Episode(menu, tuple(checks[r.rank] if r is not None else None for r in menu))

        initial = start(block.common)
        _, common = initial.run("fixed", t.p.INITIAL, details=True)
        menus = tuple(row.ranks for row in common)
        history = dict(picks=tuple(moves[r.rank] for r in block.common), menus=menus,
                       votes=tuple(row.action for row in common), delayed=tuple(row.later for row in common))
        need(assign(initial, menus, t.p.INITIAL, False) == history["votes"])
        entries = {}
        for j, name in enumerate(c.ARMS):
            pair = block.available(j)
            votes = tuple((assign(initial, menus, r, False), assign(initial, menus, r, True)) for r in pair)
            need(all(x[0] == y[0] for x, y in votes))
            proposed = tuple(moves[z.rank] if z else None for z in block.paired[j])
            actual = active(start(block.menu(j)), pair[1])
            entries[name] = dict(offers=proposed, judgment=votes, **actual)
        return dict(common=history, controls=tuple(shortlist(r, second) for r in self.controls), edits=entries)


def actual_picks(base, new):
    a, b, _, d, _, f = base
    return a, b, new[0], d, new[1], f


def paths(panel):
    result = {}
    common = panel["common"]
    base = common["picks"]
    need(set(panel["edits"]) == set(c.ARMS))
    for name, arm in panel["edits"].items():
        picks = actual_picks(base, arm["offers"])
        current = base[0]
        out = {}
        for j in range(2):
            proposal = arm["offers"][j]
            if proposal is not None:
                current = proposal
            out["D" + str(j+1)] = (current,)
            x, y = arm["judgment"][j]
            need(x[0] == y[0])
            for tag, choices in (("J", x), ("Z", y)):
                chosen = [base[v[opt]] for v, opt in zip(common["menus"], choices, strict=True)]
                out[tag + str(j+1)] = tuple(chosen)
        for label in SCHEMES[:-1]:
            slot = arm["routes"][label][-1][2]
            need(picks[slot] is not None)
            out["N" if label == "native" else label] = (picks[slot],)
        out["linear"], out["quadratic"] = [(val,) for val in panel["controls"]]
        result[name] = out
    c.check_paths(result)
    return result
