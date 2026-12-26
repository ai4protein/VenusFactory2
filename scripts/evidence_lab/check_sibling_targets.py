"""Independent replay of supervisor selection on an identical revision bank.

Use only the public numeric panel and the supplied in-memory ledger. No
selection or runtime implementation is imported. The caller authenticates
the ledger separately, including its underlying development differences.
"""
from fractions import Fraction
from math import isfinite
from numbers import Integral, Real

from .check_sibling import act


_PATHS = range(1, 13)
_ARMS = ("true", "sham", "local")
_SCORES = ("g1", "g2", "g3", "g4", "g5", "sham", "accept", "refuse",
           "original", "fixed", "equal")
_EVENTS = ("rescued", "lost", "avoided", "introduced")


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _check(value, expected, name):
    _require(isinstance(value, Real) and not isinstance(value, bool) and isfinite(value)
             and abs(value - float(expected)) < 1e-12, name)


def _integers(row, size):
    _require(len(row) == size and all(isinstance(x, Integral) and not isinstance(x, bool)
                                      for x in row), "integer evidence")
    return tuple(map(int, row))


def _returns(rule, packets, cache):
    """Sum actual trial plus retained terminal gains for each transfer packet."""
    key = tuple(rule["trial"]), tuple(rule["keep"])
    if key not in cache:
        totals = []
        for packet in packets:
            total = 0
            for row in packet:
                code = act(rule, row)
                if code:
                    total += row[3] + row[4]
                if code == 2:
                    total += row[5] + row[6]
            totals.append(total)
        cache[key] = totals
    return cache[key]


def _bank(histories, target, packets, cache):
    logical, unique = [], []
    for g in range(1, 5):
        seen = {}
        for arm in _ARMS:
            event = histories[f"{target}-{arm}"][g]
            diff = _integers(event["diff"], 8)
            # Omit the two development outcomes unavailable to the judges.
            h, a, b = sum(diff[:2]), sum(diff[2:4]), sum(diff[4:6])
            evidence = (20*h, *diff[2:6], 0, 0)
            parent, offer, original = event["parent"], event["proposal"], event["action"]
            if offer is None:
                _require(original == "failed" and not any(diff), "invalid failed offer")
                delta = (0,) * len(packets)
            else:
                _require(original == "RWA"[act(parent, evidence)], "original action")
                old = _returns(parent, packets, cache)
                new = _returns(offer, packets, cache)
                delta = tuple(x - y for x, y in zip(new, old, strict=True))
            benchmarks = {
                "accept": 2, "refuse": 0,
                "original": 0 if original == "failed" else "RWA".index(original),
                "fixed": 0 if a <= 0 else (2 if a + b > 0 else 1),
                "equal": 0 if h + a <= 0 else (2 if h + a + b > 0 else 1),
            }
            item = evidence, benchmarks, delta
            logical.append(item)
            slot = event["slot"]
            identity = parent, offer, original, diff
            if slot in seen:
                _require(identity == seen[slot], "inconsistent shared revision")
            else:
                seen[slot] = identity
                unique.append(item)
    return logical, unique


def _ranges(cells, n, scale):
    """Omitting a target changes only eleven of the twelve judges' denominators."""
    per_judge = dict.fromkeys(_PATHS, 0)
    per_target = dict.fromkeys(_PATHS, 0)
    per_packet = [0] * n
    for (j, t), gains in cells.items():
        per_judge[j] += sum(gains)
        per_target[t] += sum(gains)
        for k, x in enumerate(gains):
            per_packet[k] += x
    overall = sum(per_judge.values())
    judge = [Fraction(overall - x, 11 * 11 * n * scale) for x in per_judge.values()]
    packet = [Fraction(overall - x, 12 * 11 * (n - 1) * scale) for x in per_packet]
    target = []
    for t in _PATHS:
        unaffected = per_judge[t]
        affected = overall - unaffected - per_target[t]
        target.append((Fraction(unaffected, 11) + Fraction(affected, 10)) / (12 * n * scale))
    return {"judge": judge, "target": target, "packet": packet}


def _verify_bank(name, bank, judges, n, scale, observed):
    count = sum(map(len, bank.values()))
    _require(type(observed["n"]) is int and observed["n"] == count, name + " bank size")
    cells = {}
    counters = {k: {"actions": [0]*3, "mistakes": [0]*3, "ties": [0]*3} for k in _SCORES}
    harmful = [0]*3
    totals = dict.fromkeys(_SCORES + _EVENTS, Fraction())
    for t, revisions in bank.items():
        by_target = dict.fromkeys(totals, 0)
        for j, rules in judges.items():
            if j == t:
                continue
            gains = cells[j, t] = [0] * n
            for evidence, benchmarks, delta in revisions:
                actions = {k: act(rule, evidence) for k, rule in rules.items()}
                actions.update(benchmarks)
                positive = sum(x > 0 for x in delta)
                negative = sum(x < 0 for x in delta)
                for k, code in actions.items():
                    # An action occurs once, its consequences once per packet.
                    counters[k]["actions"][code] += 1
                    counters[k]["mistakes"][code] += negative if code == 2 else positive
                    counters[k]["ties"][code] += n - positive - negative
                    if code == 2:
                        by_target[k] += sum(delta)
                if actions["g1"] == 2:
                    harmful[actions["g5"]] += negative
                change = int(actions["g5"] == 2) - int(actions["g1"] == 2)
                if not change:
                    continue
                for p, x in enumerate(delta):
                    gains[p] += change * x
                    if x > 0:
                        by_target["rescued" if change > 0 else "lost"] += x
                    if x < 0:
                        by_target["introduced" if change > 0 else "avoided"] -= x
        # Each target has eleven eligible judges, irrespective of slot sharing.
        for k, numerator in by_target.items():
            totals[k] += Fraction(numerator, 12 * 11 * len(revisions) * n * scale)
    _require(totals["g5"] - totals["g1"] == totals["rescued"] + totals["avoided"]
             - totals["lost"] - totals["introduced"], "event accounting")
    for group, keys in (("scores", _SCORES), ("events", _EVENTS)):
        for k in keys:
            _check(observed[group][k], totals[k], f"{name} {group} {k}")
    auxiliary = {
        "target_counts": [len(bank[t]) for t in _PATHS],
        "counts": counters,
        "harmful_g1_acceptances_by_g5_action": harmful,
    }
    for key, expected in auxiliary.items():
        if key in observed:
            _require(observed[key] == expected, f"{name} {key}")
    if name == "logical":
        _require(count == 144, "logical revisions")
        for k, values in _ranges(cells, n, 12 * scale).items():
            bounds = observed["deletion"][k]
            _require(len(bounds) == 2, k + " deletion bounds")
            _check(bounds[0], min(values), k + " deletion minimum")
            _check(bounds[1], max(values), k + " deletion maximum")
    return count


def verify(ledger, rows, unit, result):
    """Check 22 judge scores, eight event means and six logical deletion bounds."""
    _require(type(unit) is int and unit > 0, "group credit unit")
    if hasattr(rows, "tolist"):
        rows = rows.tolist()
    n = len(rows)
    _require(n >= 2 and all(len(p) == 48 for p in rows), "transfer packet dimensions")
    packets = [[_integers(row, 7) for row in p] for p in rows]
    histories = ledger["histories"]
    judges, logical, unique, cache = {}, {}, {}, {}
    for j in _PATHS:
        _require(all(len(histories[f"{j}-{arm}"]) == 5 for arm in _ARMS), "generations")
        judges[j] = {f"g{g}": event["retained"]
                     for g, event in enumerate(histories[f"{j}-true"], 1)}
        judges[j]["sham"] = histories[f"{j}-sham"][4]["retained"]
        logical[j], unique[j] = _bank(histories, j, packets, cache)
    # Forty-eight programs, each scored on two trial and two terminal groups.
    scale = 4 * 48 * unit
    sizes = {name: _verify_bank(name, bank, judges, n, scale, result[name])
             for name, bank in (("logical", logical), ("unique", unique))}
    return dict(verified=True, logical=sizes["logical"], unique=sizes["unique"],
                packets=n, scores=22, event_means=8, deletion_bounds=6,
                judge_revision_packets=11 * n * sum(sizes.values()))
