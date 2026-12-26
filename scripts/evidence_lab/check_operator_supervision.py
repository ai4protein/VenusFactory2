"""Independent numerical replay of learning rules applied to their own proposal packets.

Only the prior is rounded. The three test differences stay in raw integer
units (160 per bp), including during rule fitting and threshold comparison.
There is no archive I/O, model invocation or dependency on the main scorer.
"""
from collections import Counter
from fractions import Fraction
from functools import lru_cache
from math import isclose

from scripts.evidence_lab import check_feedback_operator as replay


OFFERS = ("paired", "mixed", "pooled")
ARMS = ("aligned", "shuffled", "reject", "accept", "rollback", "empty", "empirical", "prior20", "all", "none")
EMPIRICAL = {branch: [1, 100, 1000, 20, 0, 0] for branch in replay.BRANCHES}
PACKETS = tuple(map(str, range(1, 61)))
UNIT = 160
DENOMINATOR = UNIT*200*9
INITIAL = {"reject": "R", "accept": "A", "rollback": "W"}


def _require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _columns(losses):
    _require(type(losses) is dict and set(losses) == {*OFFERS, "parent", "empirical"}
             and all(type(data) is dict and set(data) == set(PACKETS) for data in losses.values()),
             "Incomplete proposal panel")
    first = losses["parent"]["1"]
    _require(type(first) is list and len(first) >= 200, "Insufficient external groups")
    n = len(first)
    for method, data in losses.items():
        for packet, row in data.items():
            _require(type(row) is list and len(row) == n
                     and all(type(v) is int and 0 <= v <= 1_600_000 for v in row),
                     "Invalid raw group cost")
            if method == "parent":
                _require(row == data[str((int(packet)-1) % 12+1)], "Parent scores changed across packets")
            elif method == "empirical":
                _require(row == data["1"], "Empirical baseline changed across packets")
    return n


def _episodes(losses):
    """Visit historical cases in packet, offer, triple order. Each test column
    contains nine cases for each of twelve original paths, in packet order.
    """
    n = _columns(losses)
    count = (n-50)//3
    calibration = []
    test = {path: [[] for _ in range(count)] for path in replay.PATHS}
    for i, packet in enumerate(PACKETS):
        for method in OFFERS:
            difference = [a-b for a, b in zip(losses["parent"][packet], losses[method][packet], strict=True)]
            h = round(Fraction(sum(difference[:20]), 20*UNIT))
            if i < 24:
                for start in range(20, 50, 3):
                    calibration.append((h, *difference[start:start+3]))
            else:
                for j, triple in enumerate(test[str(1+i % 12)]):
                    start = 50+3*j
                    triple.append((h, *difference[start:start+3]))
    _require(len(calibration) == 720 and all(len(v) == 9 for path in test.values() for v in path),
             "Wrong allocation")
    return n, calibration, test


def _scale(spec):
    mask, dh, dx, support, cutoff, backoff = spec
    return mask, dh, dx*UNIT, support, cutoff*UNIT, backoff


def _support(test):
    # A test triple can exhibit both signs for a branch, but contributes once
    # per sign regardless of the number of packets or repeated evaluations.
    counts = {k+"_"+s: 0 for k in replay.BRANCHES for s in ("positive", "negative")}
    for triple in zip(*test.values(), strict=True):
        present = set()
        for path in triple:
            for case in path:
                branch, _, gain, _ = replay._observation(*case)
                if gain:
                    present.add(branch+("_positive" if gain > 0 else "_negative"))
        for tag in present:
            counts[tag] += 1
    return counts


def _action(mode, tables, case):
    h, x, y, _ = case
    if mode == "prior20":
        value = x+20*UNIT*h
        return "R" if value <= 0 else "A" if value+y > 0 else "W"
    if mode in ("all", "none"):
        return "A" if mode == "all" else "R"
    branch = "reject" if x <= 0 else "accept" if x+y > 0 else "rollback"
    features = h, x, 0 if branch == "reject" else y
    spec, learned = tables[branch]
    if spec is None or not replay._switch(spec, learned, features):
        return INITIAL[branch]
    if branch == "reject":
        return "A" if x+y > 0 else "W"
    return "W" if branch == "accept" else "A"


def _regret(case, action):
    _, _, y, z = case
    realized = {"R": 0, "W": y, "A": y+z}[action]
    return max(0, y, y+z)-realized


def _shape(data, n):
    _require(type(data) is dict and set(data) == set(ARMS), "Wrong supervisor arms")
    for rows in data.values():
        _require(type(rows) is dict and set(rows) == set(replay.PATHS), "Missing path")
        for series in rows.values():
            _require(type(series) is list and len(series) == 6 and all(
                type(column) is list and len(column) == n for column in series), "Wrong trajectory size")


def verify(histories, losses, levels, choices):
    """Check each decision and nine-offer mean, returning only coverage counts."""
    versions, _ = replay._histories(histories)
    n, calibration, test = _episodes(losses)
    count = (n-50)//3
    _shape(levels, count)
    _shape(choices, count)
    context = replay._context(calibration)
    shuffled = {path: {key: replay._permute(rows, path, key) for key, rows in context.items()}
                for path in replay.PATHS}

    @lru_cache(None)
    def fit(branch, path, spec):
        if spec is None:
            return None, {}
        scaled = _scale(spec)
        examples = context[branch] if path is None else shuffled[path][branch]
        return scaled, replay._table(scaled, examples)

    actions = Counter()
    checked = 0
    for path in replay.PATHS:
        retained, _ = versions[path]
        for g, current in enumerate(retained):
            for mode in ARMS:
                program = {"empirical": EMPIRICAL, "empty": replay.EMPTY}.get(mode, current)
                tables = {k: fit(k, path if mode in (k, "shuffled") else None,
                                 None if spec is None else tuple(spec)) for k, spec in program.items()}
                for j, cases in enumerate(test[path]):
                    expected = "".join(_action(mode, tables, case) for case in cases)
                    _require(choices[mode][path][g][j] == expected,
                             f"Decision mismatch: {mode} path {path} G{g} triple {j+1}")
                    amount = sum(_regret(case, action) for case, action in zip(cases, expected))
                    observed = levels[mode][path][g][j]
                    _require(type(observed) in (float, int) and
                             isclose(observed, amount/DENOMINATOR, rel_tol=0, abs_tol=1e-12),
                             f"Regret mismatch: {mode} path {path} G{g} triple {j+1}")
                    actions.update(expected)
                    checked += 1
    return dict(groups=n, triples=count, unused=n-50-3*count, adaptation=len(calibration),
                verified_choices=sum(actions.values()), verified_losses=checked,
                action_counts=dict(actions), support=_support(test))
