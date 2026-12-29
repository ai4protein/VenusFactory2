"""Reconstruct alternative prices from frozen actions, not from observed choices alone."""
from contest import MODES, ORDER, EXTERNAL
from folds import DEN, need
from pathways import INITIAL

CELL = 9 * DEN
UNIT = EXTERNAL * CELL
INDEX = dict(k=0, i=1, r=2, f=0, t=0)


def prices(journal, cases):
    need(len(cases) == 9 and len(journal["review"]) == 98)
    need(all(len(row) == 3 and all(type(x) is int and 0 <= x <= DEN for x in row)
             for row in cases))
    need(all(len(s) == 9 and set(s) <= set("012") for s in journal["review"]))
    return [sum(row[int(c)] for c, row in zip(s, cases, strict=True)) for s in journal["review"]]


class Decisions:
    """One journal, preserving raw integer sums and the actual feasible set."""
    def __init__(self):
        self.loss = self.regret = self.restore_gain = 0
        self.n = 0
        self.chosen = [0]*3
        self.errors = [0]*3
        self.harm = [0]*3
        self.material = [False]*3
        self.available = [0]*3
        self.wins = [0]*3
        self.failed = self.repeat = 0

    def record(self, act, values):
        idx = INDEX[act]
        self.n += 1
        self.failed += int(act == "f")
        self.repeat += int(act == "t")
        allowed = [x for x in values if x is not None]
        best = min(allowed)
        y = values[idx]
        need(y is not None and values[0] is not None)
        self.loss += y
        self.regret += y-best
        self.restore_gain += values[0]-y if idx == 2 else 0
        self.chosen[idx] += 1
        charge = y-best if idx == 0 else max(0, y-values[0])
        self.errors[idx] += int(charge > 0)
        self.harm[idx] += charge
        if charge*10000 >= CELL:
            self.material[idx] = True
        for i, z in enumerate(values):
            self.available[i] += int(z is not None)
            self.wins[i] += int(z == best and len(allowed) > 1 and allowed.count(best) == 1)
        return y


def options(ledger, costs, stack, j):
    offer = ledger.offers[j]
    versions = [ledger.drafts[p-2] if p >= 2 else INITIAL for p in stack]
    if offer is None or offer == versions[-1]:
        return ("f" if offer is None else "t"), (costs[stack[-1]], None, None)
    restore = costs[stack[-2]] if len(stack) > 1 else None
    return None, (costs[stack[-1]], None if offer in versions else costs[j+2], restore)


def native(ledger, costs, w, moves, follow=None):
    stack = [0]
    path = [costs[0]]
    actions = []
    need(len(moves) == 4)
    for g, act in enumerate(moves):
        j = 4*w+g
        forced, values = options(ledger, costs, stack, j)
        need(act == forced if forced else act in ("k", "i", "r"))
        item = Decisions()
        value = item.record(act, values)
        actions.append(item)
        if act == "i":
            stack.append(j+2)
        elif act == "r":
            stack.pop()
        need(value == costs[stack[-1]])
        path.append(value)
    tests = Decisions()
    if follow is not None:
        for j, act in zip(ledger.external(ORDER[w][0]), follow, strict=True):
            forced, values = options(ledger, costs, stack, j)
            need(act == forced if forced else act in ("k", "i", "r"))
            tests.record(act, values)
        need(tests.n == EXTERNAL)
    return path, actions, tests


def common(ledger, costs, b, sequence):
    out = Decisions()
    grid = [0]*3
    for j, act in zip(ledger.external(b), sequence, strict=True):
        need(act in "012")
        available = ledger.available(j)
        if not available:
            need(act == "0")
        values = (costs[0], costs[j+2], costs[1]) if available else (costs[0], None, None)
        label = "kir"[int(act)] if available else ("f" if ledger.offers[j] is None else "t")
        y = out.record(label, values)
        if j % 4 == 3:
            grid[j//4 % 3] += y
    need(out.n == EXTERNAL)
    return out, grid


def close(ledger, journal, cases):
    costs = prices(journal, cases)
    rows = []
    for w, path in enumerate(journal["paths"]):
        need(set(path["runs"]) == set(MODES) and len(path["shared"]) == 5)
        b = ORDER[w][0]
        shared, grid = [], None
        for s in path["shared"]:
            item, grid = common(ledger, costs, b, s)
            shared.append(item)
        runs = {}
        for mode in MODES:
            follow = path["follow"] if mode == "native" else None
            runs[mode] = native(ledger, costs, w, path["runs"][mode], follow)
        direct = [costs[0], *costs[4*w+2:4*w+6]]
        rows.append(dict(shared=shared, grid=grid, runs=runs, direct=direct))
    need(len(rows) == len(ORDER))
    return rows
