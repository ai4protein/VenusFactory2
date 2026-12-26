"""Independent numerical audit of the fixed-admission transfer experiment.

All inputs are supplied in memory. No generator, production scorer, model
client, archive reader or new document source is required.
"""
from __future__ import annotations

from collections import Counter
from fractions import Fraction
from math import isfinite


ARMS = ("inherit", "reset", "inherit_state", "reset_state")
METHODS = (*ARMS, *("common_"+a for a in ARMS), "continue", "x", "xy")
CHAINS = range(1, 7)
STEPS = (0, -1, 1, -2, 2)
INITIAL = dict(seed=[50, 0], direction=[0, 0], regions=[], window=1)


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _donor_key(rule):
    gate, carry, cuts = rule["gate"], rule["carry"], rule["cuts"]
    _require(type(carry) is int and 0 <= carry <= 100 and len(cuts) == 9
             and all(type(v) is int and -10001 <= v <= 10000 for v in [gate, *cuts]),
             "Invalid donor parameters")
    return gate, carry, tuple(cuts)


def _bank(histories):
    """Slot identity, not the eventual action, defines the physical offer."""
    folds = []
    for suppliers in ((1, 2, 3), (4, 5, 6)):
        slots = {}
        for chain in suppliers:
            for arm in ("active", "frozen", "state"):
                path = histories[f"{chain}-{arm}"]
                _require(len(path) == 5, "Donor path length")
                for g, event in enumerate(path, 1):
                    slot = f"g{g}-c{chain}-"+("shared" if g == 1 else arm)
                    _require(event["slot"] == slot, "Wrong donor slot")
                    old = _donor_key(event["before"])
                    error = event["error"]
                    _require((error is None or type(error) is str and error.strip())
                             and (event["proposal"] is None) == bool(error), "Donor failure status")
                    new = old if error else _donor_key(event["proposal"])
                    record = old, new, error
                    _require(slots.setdefault(slot, record) == record, "Shared donor disagreement")
        _require(len(slots) == 39, "Donor coverage")
        folds.append(Counter((a, b) for a, b, _ in slots.values()))
    return tuple(folds)


def _payoff(rule, comparisons):
    """Paired opportunity loss differences cancel the two oracle terms."""
    gate, carry, cuts = rule
    reward = 0
    for x, y, z in comparisons:
        if x > gate:
            reward += y
            i = 0 if x < 0 else 1 if x == 0 else 2
            j = 0 if y < 0 else 1 if y == 0 else 2
            if carry*(x-y) > 100*(cuts[3*i+j]-y):
                reward += z
    return reward


def _signals(pools, folds):
    _require(len(pools) == 9 and all(len(row) == 16 and all(
        type(v) is int and 0 <= v <= 10000 for v in row) for row in pools), "Pool dimensions or credit")
    gains = [[value-row[0] for value in row[1:]] for row in pools]
    segments = [list(zip(*gains[start:start+3], strict=True)) for start in (0, 3, 6)]
    rules = {rule for fold in folds for pair in fold for rule in pair}
    values = {r: [_payoff(r, triples) for triples in segments] for r in rules}
    out = []
    for bank in folds:
        trials = Counter()
        for (old, new), count in bank.items():
            # One rounding after summing all 15 comparisons and both periods.
            triple = tuple(round(Fraction(b-a, 30)) for a, b in
                           zip(values[old], values[new], strict=True))
            trials[triple] += count
        _require(trials.total() == 39, "Missing physical offers")
        out.append(trials)
    return out


def _summaries(queries, folds):
    """Aggregate only after the per-query offer gains have been rounded."""
    blocks = [(0, Counter()), (0, Counter())]
    for pools in queries:
        for i, observations in enumerate(_signals(pools, folds)):
            base, terminal = blocks[i]
            for (x, y, z), n in observations.items():
                base += n*(max(-y, 0) if x > 0 else max(y, 0))
                base += n*max(z, 0)
                if x > 0:
                    terminal[x, y] += n*z
            blocks[i] = base, terminal
    return blocks


def _positions(program, common):
    """Represent cutoffs on the same integer scale as the weighted score."""
    w, cut = (50, 0) if common else program["seed"]
    dw, dc = program["direction"]
    for step in STEPS:
        zones = tuple((l, h, a, b, 100*((0 if common else intercept)+step*slope))
                      for l, h, a, b, intercept, slope in program["regions"])
        yield min(100, max(0, w+step*dw)), 100*(cut+step*dc), zones


def _reward(candidate, terminal):
    carry, threshold, zones = candidate
    total = 0
    for (x, y), zsum in terminal.items():
        if zsum:
            cutoff = threshold
            for low, high, bottom, top, addition in zones:
                if low <= x <= high and bottom <= y <= top:
                    cutoff += addition
            if 100*y + carry*(x-y) > cutoff:
                total += zsum
    return total


def _empirical(terminal, use_y):
    # Force continuation first. For equal reward prefer the earliest cutoff.
    values = Counter()
    for (x, y), zsum in terminal.items():
        values[x+y if use_y else x] += zsum
    best, winner = sum(values.values()), (100, 0, ())
    for limit in sorted(values):
        reward = sum(v for k, v in values.items() if k > limit)
        if reward > best:
            best = reward
            winner = (50, 50*limit, ()) if use_y else (100, 100*limit, ())
    return winner


def _fit(histories, terminal):
    """All paths and windows see the same single, pooled calibration block."""
    controls = {"continue": (100, 0, ()), "x": _empirical(terminal, False),
                "xy": _empirical(terminal, True)}
    fitted, scores = {}, {}
    for c in CHAINS:
        for arm in ARMS:
            path = histories[f"{c}-{arm}"]
            _require(len(path) == 5, "Review path length")
            for g, program in enumerate([INITIAL]+[entry["retained"] for entry in path]):
                for common in (False, True):
                    candidates = list(_positions(program, common))
                    for p in candidates:
                        if p not in scores:
                            scores[p] = _reward(p, terminal)
                    key = ("common_" if common else "")+arm, str(c), g
                    fitted[key] = max(candidates, key=scores.__getitem__)
        for name, rule in controls.items():
            for g in range(6):
                fitted[name, str(c), g] = rule
    return fitted


def check(histories, bank, calibration, rows, result) -> None:
    """Recompute every [method][path][checkpoint][group] loss to 1e-12 pp."""
    _require(len(calibration) == 63 and len({r["topic"] for r in calibration}) == 63,
             "Expected 63 distinct calibration topics")
    _require(rows and len({r["topic"] for r in rows}) == len(rows), "Evaluation group identities")
    losses = result["losses"]
    _require(set(losses) == set(METHODS), "Missing or unexpected method")
    for method, table in losses.items():
        _require(set(table) == set(map(str, CHAINS)), "Incorrect paths for "+method)
        for generations in table.values():
            _require(len(generations) == 6 and all(len(column) == len(rows) for column in generations),
                     "Loss dimensions for "+method)

    donors = _bank(bank)
    histories_by_fold = _summaries((r["pools"] for r in calibration), donors)
    fitted = [_fit(histories, signals) for _, signals in histories_by_fold]
    for i, row in enumerate(rows):
        _require(len(row["reviews"]) == 6, "Expected six queries")
        totals = Counter()
        for held_out, (base, signals) in enumerate(_summaries(row["reviews"], donors)):
            opposing = fitted[1-held_out]
            numerator = {p: base-_reward(p, signals) for p in set(opposing.values())}
            for key, choice in opposing.items():
                totals[key] += numerator[choice]
        for (method, path, g), numerator in totals.items():
            actual = losses[method][path][g][i]
            expected = numerator/(200*6*78)
            _require(type(actual) in (int, float) and isfinite(actual) and abs(actual-expected) <= 1e-12,
                     f"Loss differs at {method}/{path}/G{g}/group {i+1}")
