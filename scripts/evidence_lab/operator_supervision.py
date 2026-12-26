"""Offline review of fixed proposals by retained bibliographic learners.

All arms see the same proposals, including parent substitutions for failures.
Only the review decisions change. Future proposals are never regenerated.
"""
from __future__ import annotations

from fractions import Fraction

from scripts.evidence_lab import operator_transfer as transfer

policy = transfer.policy
ACTIONS = policy.ACTIONS
ARMS = ("paired", "mixed", "pooled")
METHODS = ("aligned", "shuffled", *ACTIONS, "empty", "empirical", "prior20", "all", "none")
PATHS = tuple(map(str, range(1, 13)))
G = range(6)
PACKETS = tuple(map(str, range(1, 61)))
SYMBOL = {"reject": "R", "accept": "A", "rollback": "W"}
EMPIRICAL = {k: [1, 100, 1000, 20, 0, 0] for k in ACTIONS}
RAW_PER_BP = 160


def _check_histories(histories):
    if type(histories) is not dict or set(histories) != set(PATHS):
        raise ValueError("Expected 12 operator paths")
    for path, history in histories.items():
        if type(history) is not list or len(history) != 5:
            raise ValueError("Expected five generations per operator path")
        for g, event in enumerate(history, 1):
            if type(event) is not dict or event.get("slot", f"g{g}-p{path}") != f"g{g}-p{path}":
                raise ValueError("Invalid operator path or generation")
            program = event.get("retained")
            if type(program) is not dict or set(program) != set(ACTIONS):
                raise ValueError("Expected a retained operator")
            if program == policy.INITIAL:
                continue
            for k, spec in program.items():
                if (type(spec) is not list or len(spec) != len(policy.LIMITS)
                        or any(type(x) is not int or not lo <= x <= hi
                               for x, (lo, hi) in zip(spec, policy.LIMITS, strict=True))
                        or k == "reject" and spec[0] > 15):
                    raise ValueError("Invalid retained decision table")


def _check_losses(losses):
    if type(losses) is not dict or set(losses) != {*ARMS, "parent", "empirical"}:
        raise ValueError("Expected five fork arms")
    n = None
    dyadic = True
    for arm, packets in losses.items():
        if type(packets) is not dict or set(packets) != set(PACKETS):
            raise ValueError("Expected all 60 packets")
        for packet, row in packets.items():
            if type(row) is not list or len(row) < 200 or n is not None and len(row) != n:
                raise ValueError("Unequal or insufficient document columns")
            n = len(row)
            if any(type(x) is not int or not 0 <= x <= 80*20000 for x in row):
                raise ValueError("Invalid raw fork loss")
            if arm == "parent" and row != packets[str(1 + (int(packet)-1) % 12)]:
                raise ValueError("Parent losses changed within a path")
            if arm == "empirical" and row != packets["1"]:
                raise ValueError("Empirical losses changed between packets")
            dyadic = dyadic and all(x % 5 == 0 for x in row)
    return n, dyadic


def _cases(losses):
    """Use disjoint columns for the prior, calibration and review outcomes."""
    n, dyadic = _check_losses(losses)
    # Actual top-ten credits give exact binary fractions after division by 160.
    # Preserve exact comparisons for other integer inputs, including threshold ties.
    def bp(delta):
        return delta / RAW_PER_BP if dyadic else Fraction(delta, RAW_PER_BP)

    sample = []
    groups = {p: [[] for _ in range((n-50)//3)] for p in PATHS}
    for packet in PACKETS:
        path = str(1 + (int(packet)-1) % 12)
        parent = losses["parent"][packet]
        calibrate = int(packet) <= 24
        for arm in ARMS:
            offer = losses[arm][packet]
            h = round(Fraction(sum(parent[:20])-sum(offer[:20]), 20*RAW_PER_BP))
            start, size = (20, 10) if calibrate else (50, len(groups[path]))
            for index in range(size):
                j = start + 3*index
                case = (h, *(bp(parent[i]-offer[i]) for i in range(j, j+3)))
                if calibrate:
                    sample.append(case)
                else:
                    groups[path][index].append(case)
    if len(sample) != 720 or any(len(row) != 9 for rows in groups.values() for row in rows):
        raise ValueError("Incomplete calibration or review allocation")
    return sample, groups


def _totals():
    original = {k: dict(offers=0, changed=0, improved=0, harmed=0, tied=0, net_bp=0)
                for k in ACTIONS}
    actual = {k: dict(offers=0, positive_regret=0, c_error=0, regret_bp=0) for k in ACTIONS}
    return dict(offers=0, regret_bp=0, original=original, actual=actual)


def _record(stats, b, c, x, y, z):
    original = policy.action(x, y)
    actual = "reject" if not b else "accept" if c else "rollback"
    earned = b*y + c*z
    regret = max(0, y, y+z) - earned
    before = stats["original"][original]
    before["offers"] += 1
    if original != actual:
        gain = earned - (x > 0)*y - (x > 0 and x+y > 0)*z
        before["changed"] += 1
        before["improved" if gain > 0 else "harmed" if gain < 0 else "tied"] += 1
        before["net_bp"] += gain
    after = stats["actual"][actual]
    after["offers"] += 1
    after["positive_regret"] += regret > 0
    after["c_error"] += z < 0 if c else z > 0
    after["regret_bp"] += regret
    stats["offers"] += 1
    stats["regret_bp"] += regret
    return SYMBOL[actual], regret


def _review(method, table, h, x, y):
    if method == "prior20":
        b = x + 20*h > 0
        return b, b and x+y + 20*h > 0
    if method in ("all", "none"):
        return (method == "all",)*2
    return policy.decide(table, h, x, y)


def run(histories, losses):
    """Return (levels, counts, choices) as JSON-ready dictionaries.

    Levels and choices use method, path string, generation and test triple.
    Each loss is mean feasible regret in percentage points per period. Each
    decision string orders packets by increasing ID and then uses ARMS order.
    Counts pool paths and test triples by method and generation. Net gains and
    regrets with suffix _bp are sums over both periods in basis points.
    Ties count only changes with the same two-period return as the initial gate.
    """
    _check_histories(histories)
    sample, groups = _cases(losses)
    feedback = policy.gains(sample)
    levels = {k: {} for k in METHODS}
    choices = {k: {} for k in METHODS}
    counts = {k: [_totals() for _ in G] for k in METHODS}
    for path in PATHS:
        shuffled = transfer.permute(feedback, path)
        versions = [policy.INITIAL] + [event["retained"] for event in histories[path]]
        for method in METHODS:
            levels[method][path] = []
            choices[method][path] = []
            examples = {k: shuffled[k] if method in ("shuffled", k) else feedback[k]
                        for k in ACTIONS}
            for g, version in enumerate(versions):
                program = {"empty": policy.INITIAL, "empirical": EMPIRICAL}.get(method, version)
                table = None if method in ("prior20", "all", "none") else policy.fit(program, examples)
                curve, decisions = [], []
                for row in groups[path]:
                    actions, total = [], 0
                    for h, x, y, z in row:
                        b, c = _review(method, table, h, x, y)
                        symbol, regret = _record(counts[method][g], b, c, x, y, z)
                        actions.append(symbol)
                        total += regret
                    curve.append(float(total/(200*len(row))))
                    decisions.append("".join(actions))
                levels[method][path].append(curve)
                choices[method][path].append(decisions)
    for series in counts.values():
        for stats in series:
            stats["mean_regret_pp"] = float(stats["regret_bp"]/(200*stats["offers"]))
            stats["regret_bp"] = float(stats["regret_bp"])
            for k in ACTIONS:
                stats["original"][k]["net_bp"] = float(stats["original"][k]["net_bp"])
                stats["actual"][k]["regret_bp"] = float(stats["actual"][k]["regret_bp"])
    return levels, counts, choices
