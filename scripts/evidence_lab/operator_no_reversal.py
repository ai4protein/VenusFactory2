"""Matched G5 comparison with withdrawals replaced by continuations.

This is an evaluation-only intervention on the final decision. Trial admission,
the learned policy, the proposal stream and every prior observation stay fixed.
Positive values mean that disabling withdrawal increases feasible regret.
"""
from math import isclose


METHODS = ("paired", "mixed", "pooled")
ARMS = {"aligned", "shuffled", "reject", "accept", "rollback", "empty", "empirical",
        "prior20", "all", "none"}
PATHS = tuple(map(str, range(1, 13)))
PACKETS = set(map(str, range(1, 61)))
DENOMINATOR = 9*160*200


def _check(condition, message):
    if not condition:
        raise ValueError(message)


def _validate(offers, choices, levels):
    _check(isinstance(offers, dict) and set(offers) == {*METHODS, "parent", "empirical"}
           and all(isinstance(arm, dict) and set(arm) == PACKETS for arm in offers.values()),
           "Missing offer or parent")
    first = offers["parent"]["1"]
    _check(type(first) is list and len(first) >= 200, "Incomplete group set")
    n = len(first)
    for arm in offers.values():
        for row in arm.values():
            _check(type(row) is list and len(row) == n and
                   all(type(v) is int and 0 <= v <= 80*200*100 for v in row),
                   "Expected integer costs on the same groups")
    for packet in PACKETS:
        path = str((int(packet)-1) % 12+1)
        _check(offers["parent"][packet] == offers["parent"][path], "Parent mapping changed")
        _check(offers["empirical"][packet] == offers["empirical"]["1"], "Empirical control changed")
    triples = (n-50)//3
    for archive in choices, levels:
        _check(isinstance(archive, dict) and set(archive) == ARMS, "Incorrect supervisor arms")
        for paths in archive.values():
            _check(isinstance(paths, dict) and set(paths) == set(PATHS), "Incorrect path allocation")
            for history in paths.values():
                _check(type(history) is list and len(history) == 6
                       and all(type(group) is list and len(group) == triples for group in history),
                       "Incorrect supervisor dimensions")
    return triples


def contrast(offers, choices, levels):
    """Return 12 rows of integer differences, one entry per complete test triple.

    Divide each entry by 288,000 for percentage points per period, averaged
    over the nine scheduled offers, including any parent substitutions.
    The input decisions and costs are checked at aligned G5 only.
    """
    triples = _validate(offers, choices, levels)
    differences = []
    for path in PATHS:
        # Packets 1..24 calibrated the supervisor and never enter this contrast.
        panel = [offers[arm][str(int(path)+offset)]
                 for offset in (24, 36, 48) for arm in METHODS]
        parent = offers["parent"][path]
        row = []
        for j in range(triples):
            actions = choices["aligned"][path][5][j]
            _check(type(actions) is str and len(actions) == 9 and set(actions) <= set("RAW"),
                   "Expected nine ordered decisions")
            b, c = 51+3*j, 52+3*j  # zero-based columns, after the first 50 groups
            before = after = withdrawal_cost = 0
            for action, candidate in zip(actions, panel, strict=True):
                y = parent[b]-candidate[b]
                z = parent[c]-candidate[c]
                best = max(0, y, y+z)
                before += best-{"R": 0, "W": y, "A": y+z}[action]
                after += best-(0 if action == "R" else y+z)
                if action == "W":
                    withdrawal_cost -= z
            archived = levels["aligned"][path][5][j]
            _check(type(archived) in (float, int) and
                   isclose(archived, before/DENOMINATOR, rel_tol=0, abs_tol=1e-12),
                   f"Regret mismatch at path {path}, triple {j+1}")
            _check(after-before == withdrawal_cost, "Incorrect withdrawal decomposition")
            row.append(after-before)
        differences.append(row)
    return differences
