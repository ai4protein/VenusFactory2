"""Eager, numerical reconstruction of the entire evaluation before target release."""
from literature_http import need
from read_controls import alt

NAMES = ("initial", "shared", "paired2", "paired3", "paired4", "paired5", "displaced5", "withheld5", "regret")
MODES = ("native", "static", "latest", "greedy", "frozen", "coupled", "cumulative", "no_review_return",
         "no_rank_return", "fixed")


def restored(review, menus, evidence, mask):
    buffer = (0, 0)
    result = []
    for t, active in enumerate(menus, 1):
        _, view, late = alt.views(t, active, evidence, mask)
        action, _, observations = alt.verdict(review, view, buffer, False)
        result.append(action)
        if not mask:
            buffer = alt.advance(review, observations, buffer, action, late)
    return result


def reconstruct(base, edits, priors, observed, flags, target, coefficients):
    need(len(base) == 6 and set(edits) == set(NAMES))
    programs = [v for pair in edits.values() for v in pair if v] + base
    keys = {z["rank"] for z in programs}
    sheets = {k: alt.checklist(k, observed, flags, priors[k]) for k in keys}
    regions = {k: alt.top(alt.ordered(k, target), 16) for k in keys}
    records = [sheets[p["rank"]] for p in base]
    baseline = [regions[p["rank"]] for p in base]
    rows = alt.replay(base, records, "frozen")[0]
    current = [0]
    menus, votes, delayed = [], [], []
    for turn, (action, _, rank, _) in enumerate(rows, 1):
        options = alt.possible(current, turn)
        menus.append(options)
        votes.append(action)
        delayed.append(alt.views(turn, options, records, False)[2])
        alt.move(current, action, options)
        need(current[-1] == rank)
    need(restored(base[0], menus, records, False) == votes)
    entries = {}
    for name in NAMES:
        x, y = edits[name]
        history = [base[0], base[1], x, base[3], y, base[5]]
        first = x or base[0]
        last = y or first
        judges = [[restored(r, menus, records, m) for m in (False, True)] for r in (first, last)]
        choices = {}
        context = [sheets[p["rank"]] if p else None for p in history]
        for method in MODES:
            route, rows, next_choices = alt.replay(history, context, method, last if method == "fixed" else None)
            choices[method] = route
            if method == "native":
                trace, authority = rows, next_choices
        results = [regions[r["rank"]] if r else None for r in (x, y)]
        entries[name] = dict(judgment=judges, offers=results, routes=choices, trace=trace, next_choice=authority)
    return dict(edits=entries, controls=alt.supervised(target, *coefficients),
                common=dict(picks=baseline, menus=menus, votes=votes, delayed=delayed))


class Checker:
    def __init__(self, summary, assignments, fitting):
        self.summary, self.coefficients = summary, summary["weights"]
        self.by = {(z["block"], z["arm"]): z["edits"] for z in assignments}
        need(len(self.by) == 108)
        terms = set(summary["formulas"]) | {alt.BASE["rank"]}
        terms.update(v["rank"] for changes in self.by.values() for v in changes if v)
        self.priors = {k: alt.fitting_precision(k, fitting) for k in terms}

    def read(self, b, observed, flags, target):
        base = [alt.BASE] + [dict(alt.BASE, rank=self.summary["formulas"][k]) for k in self.summary["orders"][b]]
        edits = {a: self.by[b, a] for a in NAMES}
        return reconstruct(base, edits, self.priors, observed, flags, target, self.coefficients)


def extract(data):
    outcomes = {}
    table = data["common"]["picks"]
    for a in NAMES:
        v = data["edits"][a]
        draft = v["offers"]
        selected = {}
        for r in range(2):
            use = [table[0]] + [x for x in draft[:r + 1] if x is not None]
            selected["D" + str(r + 1)] = [use[-1]]
            for k, name in enumerate(("J", "Z")):
                column = []
                for t in range(5):
                    action = v["judgment"][r][k][t]
                    idx = data["common"]["menus"][t][action]
                    column.append(table[idx])
                selected[name + str(r + 1)] = column
        candidates = list(table)
        candidates[2], candidates[4] = draft
        for i, name in enumerate(("linear", "quadratic")):
            selected[name] = [data["controls"][i]]
        for step in MODES[:-1]:
            rank = [0]
            for n, row in enumerate(v["routes"][step], 1):
                if row[0] == 1:
                    rank.append(n)
                if row[0] == 2:
                    rank.pop()
                need(rank[-1] == row[2] and candidates[rank[-1]] is not None)
            selected["N" if step == "native" else step] = [candidates[rank[-1]]]
        outcomes[a] = selected
    return outcomes
