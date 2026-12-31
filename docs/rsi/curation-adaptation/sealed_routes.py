"""Freeze ranking choices without holding or reading the target annotations."""
from dataclasses import dataclass
from functools import lru_cache

from decision_trace import Episode, need, p
from paired_comparisons import FIXED, KEYS, RESTARTS, bounds, select, slot
from shortlists import Document, Marked, Ridge, fit_set, prior, shortlist, support
from wave_summary import carried


@dataclass(frozen=True, slots=True)
class Block:
    menus: tuple

    def __post_init__(self):
        need(type(self.menus) is tuple and len(self.menus) == 3)
        need(all(type(row) is tuple and len(row) == 6 and row[0] == p.INITIAL and
                 all(v is None or type(v) is p.Rule for v in row) for row in self.menus))
        need(len({m[1] for m in self.menus}) == 1, "G1 must be shared")

    def effective(self, arm, g):
        return carried(self.menus[arm][:g + 1])

    def repetitions(self):
        rows = []
        for arm, menu in enumerate(self.menus):
            for i, current in enumerate(menu[1:], 1):
                if current is None:
                    rows.append((arm, i, 0, 0, 0, 0))
                else:
                    past = [v for v in menu[:i] if v is not None]
                    reviewer = ("install", "restore", "update", "probe")
                    def same(v):
                        return all(getattr(v, n) == getattr(current, n) for n in reviewer)

                    rows.append((arm, i, 1, int(any(x.rank == current.rank for x in past)),
                                 int(any(same(x) for x in past)), int(current in past)))
        return tuple(rows)


class Session:
    """A prespecified fitting set and controls. No assessment record is cached here."""

    def __init__(self, fitting, controls):
        fit_set(fitting)
        need(len(controls) == 2 and all(type(x) is Ridge for x in controls))
        need(not controls[0].quadratic and controls[1].quadratic)
        self.controls = controls
        self.bias = lru_cache(maxsize=157)(lambda rank: prior(rank, fitting))

    def evaluate(self, block, observed, target):
        need(type(block) is Block and type(observed) is Marked and type(target) is Document)
        options = {r.rank for menu in block.menus for r in menu if r is not None}
        sheets = {r: support(r, observed, self.bias(r)) for r in options}
        picks = {r: shortlist(r, target) for r in options}
        baselines = tuple(shortlist(r, target) for r in self.controls)
        return Routes(block, sheets, picks, baselines)


def functions(rule, mode):
    if mode == "probe":
        return rule.probe
    if mode in ("fixed", "masked"):
        return rule.install, rule.restore, rule.update
    need(rule is None)


def code(rows):
    return tuple((z.action, z.transfer, z.ranks[z.action], z.reviewers[z.transfer]) for z in rows)


class Routes:
    """Deterministic evaluation for one writer and one article pair, with a common target."""

    def __init__(self, block, sheets, picks, supervised):
        self.block = block
        self.options = tuple(tuple(None if r is None else picks[r.rank] for r in m)
                             for m in block.menus)
        self.episodes = tuple(Episode(m, tuple(None if r is None else sheets[r.rank] for r in m))
                              for m in block.menus)
        self.supervised = supervised
        self.rows = {}
        self.book = {}
        self.paths = {}
        self.native()
        self.tests()
        self.limits = bounds(self.book)

    def run(self, arm, mode, rule=None):
        key = arm, mode, functions(rule, mode)
        if key not in self.rows:
            self.rows[key] = self.episodes[arm].run(mode, rule, details=True)[1]
        return self.rows[key]

    def chosen(self, arm, rows):
        return tuple(self.options[arm][s.ranks[s.action]] for s in rows)

    def native(self):
        order = []
        for arm, menu in enumerate(self.block.menus):
            rows = self.run(arm, "native")
            self.paths[("native", arm)] = code(rows)
            chosen = (self.options[arm][0], *self.chosen(arm, rows))
            current = 0
            for t, draft in enumerate(menu):
                if draft is not None:
                    current = t
                self.book[slot("D", t, arm)] = (self.options[arm][current],)
                self.book[slot("N", t, arm)] = (chosen[t],)
            for mode in FIXED[:-2]:
                trajectory = self.run(arm, mode)
                self.paths[(mode, arm)] = code(trajectory)
                values = self.chosen(arm, trajectory)
                self.book[slot(mode, arm=arm)] = (values[-1],)
                if mode == "cumulative":
                    order.extend(values[1:])
                if mode == "static":
                    need(len(set(values)) == 1)
                if mode == "latest":
                    need(all(self.book[slot("D", u + 1, arm)] == (v,) for u, v in enumerate(values)))
        self.book[slot("C")] = tuple(order)
        for method, selected in zip(FIXED[-2:], self.supervised, strict=True):
            self.book[slot(method)] = (selected,)

    def tests(self):
        for arm in range(3):
            for generation in range(6):
                intervention = self.block.effective(arm, generation)
                for key, mode in zip(KEYS, RESTARTS, strict=True):
                    series = []
                    for menu in range(3):
                        rows = self.run(menu, mode, intervention)
                        expected = self.run(menu, "native") if mode == "probe" else self.run(menu, "fixed", intervention)
                        need(expected[0].action == rows[0].action, "first turn drift")
                        self.paths[(key, arm, generation, menu)] = code(rows)
                        series.append(self.chosen(menu, rows))
                    select(key, series, arm, generation, self.book)

    def reviewer_record(self, arm, turn):
        """Shadow votes at the next turn on the identical factual ranking menu."""
        need(arm in range(3) and 1 <= turn <= 4)
        factual = self.run(arm, "native")
        step, later = factual[turn - 1], factual[turn]
        prefix = tuple(z.ranks for z in factual[:turn + 1])
        votes = []
        for which in step.reviewers:
            if which is None:
                votes.append(None)
                continue
            reviewer = self.block.menus[arm][which]
            decisions = self.episodes[arm].past(reviewer, prefix, False)[1]
            votes.append(decisions[-1].choice)
        need(votes[step.transfer] == later.action)
        return tuple(votes)

    def archive(self):
        """Keep the observations, both sets of choices, and all masks before grading."""
        records = []
        for arm in range(3):
            native = self.run(arm, "native")
            reviews = [self.reviewer_record(arm, turn) for turn in range(1, 5)]
            sheets = [None if z is None else (z.prior, z.picks, z.hits) for z in self.episodes[arm].sheets]
            records.append(dict(native=[z.trace() for z in native], reviews=reviews, sheets=sheets))
        return dict(choices=[(*k, v) for k, v in sorted(self.paths.items())], observations=records,
                    masks=self.options, fixed=self.supervised, bounds=self.limits)
