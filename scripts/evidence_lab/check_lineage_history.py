"""Independent development replay using archived ranking credits and declared rules.

The ledger is an input. This module does not read prompts, receipts, text, or
evaluation panels. Callers can supply the allocation seed to check slot order.
"""
from collections import Counter
from fractions import Fraction
from functools import lru_cache
from hashlib import sha256
from itertools import product
import json

from scripts.evidence_lab import check_lineage, operator_episodes


YEARS = {"2022": 87, "2023": 90, "2024": 89, "2025": 89}
CONDITIONS = ("adaptive", "blind", "fixed", "mixed")
PATHS = range(1, 13)
FIXED = [0, 50, 0]
INITIAL = dict(generate=[1]+[0]*7, mass=[100, 0, 0, 0], trial=[0]*8, review=[0]*9, gate=FIXED)
INNER = ("generate", "mass", "trial", "review")


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _canonical(value):
    return json.dumps(value, separators=(",", ":"), sort_keys=True, allow_nan=False)


def _compare(actual, expected, name):
    # Distinguish 1, True and 1.0 in JSON records.
    _require(_canonical(actual) == _canonical(expected), f"Mismatch in {name}")


def _hash(*parts):
    return sha256("|".join(map(str, parts)).encode("ascii")).digest()


def _panels(plan, prior):
    """Reconstruct the four-year split, ordered group identities and prior."""
    data = operator_episodes._history()
    _require(set(data) == set(YEARS), "Unexpected panel years")
    splits = {}
    raw = []
    for year, size in YEARS.items():
        _require(set(data[year]) == set(range(1, size+1)), "Incomplete historical panel")
        ids = sorted(data[year], key=lambda i: _hash("vf-operator-split-v1", year, i))
        splits[year] = dict(prior=ids[:17], adaptation=ids[17:27], training=ids[27:87],
                            unused=ids[87:])
        raw.extend(pool for i in ids[:17] for article in data[year][i] for pool in article)
    n = len(raw)
    _require(n == 3672, "Prior group count")
    totals = list(map(sum, zip(*raw, strict=True)))
    _compare(prior, [round(Fraction(t, n)) for t in totals], "historical leader credits")
    batches = {}
    for p in PATHS:
        batches[str(p)] = [dict() for _ in range(15)]
        for year in YEARS:
            order = sorted(splits[year]["training"],
                           key=lambda i: _hash("vf-operator-train-v1", year, p, i))
            for j, i in enumerate(order):
                batches[str(p)][j//4].setdefault(year, []).append(i)
    expected = dict(splits=splits, batches=batches, totals=totals, denominator=n,
                    sources=operator_episodes.SOURCES,
                    salts={k: f"vf-operator-{k}-v1" for k in ("split", "train", "pairs")},
                    prior=[[round(Fraction(b-a, n)) for b in totals] for a in totals])
    _compare(plan, expected, "development allocation")
    return data, batches


def _payoff(action, y, z):
    return 0 if action == "R" else y if action == "W" else y+z


def _wrong(action, z):
    return int(z < 0 if action == "A" else z > 0)


def _group(program, prior, matrix):
    """One fresh ranking replay. Store only the additive sufficient statistics."""
    rows = check_lineage.replay(program, prior, matrix)
    _require(len(rows) == 18, "Expected 18 ranking opportunities")
    stats = Counter()
    for old, offer, _, y, z, action, earned in rows:
        stats["credit"] += earned
        stats["shifts"] += old != offer
        stats[action, "n"] += 1
        stats[action, "z"] += z
        stats[action, "mistakes"] += _wrong(action, z)
        stats[action, "loss"] += max(0, y, y+z)-_payoff(action, y, z)
    return stats


def _supervision(parent, offered, bank):
    """Apply two gates to every previous offer in 16 circular six-group windows."""
    by_action = {k: [0]*4 for k in "RAW"}
    savings = []
    circular = [d+d[:5] for d in bank]
    for start in range(16):
        value = 0
        for gains in circular:
            a = gains[start:start+2]
            b = gains[start+2:start+4]
            baseline = check_lineage.gate(parent, a, b)
            choice = check_lineage.gate(offered, a, b)
            y, z = sum(b), sum(gains[start+4:start+6])
            now = _payoff(choice, y, z)
            value += now-_payoff(baseline, y, z)
            row = by_action[choice]
            row[0] += 1
            row[1] += _wrong(choice, z)
            row[2] += max(0, y, y+z)-now
            row[3] += choice != baseline
        savings.append(value)
    return dict(saving=savings, by_action=by_action)


def _batch(before, offer, earlier, ids, lookup):
    def evaluate(rule):
        ranker = tuple(tuple(rule[k]) for k in INNER)
        return [lookup(ranker, year, topic) for year, topic in ids]

    def delta(left, right):
        return [b["credit"]-a["credit"] for a, b in zip(left, right, strict=True)]

    left, right = evaluate(before), evaluate(offer)
    chosen = Counter()
    for row in right:
        chosen.update(row)
    branches = {k: {field: chosen[k, field] for field in ("n", "mistakes", "z", "loss")}
                for k in "RAW"}
    bank = [delta(evaluate(old), evaluate(new)) for old, new in earlier]
    return dict(before=[r["credit"] for r in left], after=[r["credit"] for r in right],
                saving=delta(left, right), details=dict(shifts=chosen["shifts"], by_action=branches),
                supervision=_supervision(before["gate"], offer["gate"], bank))


def _grants(acting, phase_one, phase_two, forced):
    """Resolve both votes with the parent gate. C is unavailable here."""
    if forced:
        return [forced, forced]
    return [check_lineage.gate(acting, a, b)
            for a, b in zip(phase_one, phase_two, strict=True)]


def _signals(batch):
    return batch["saving"], batch["supervision"]["saving"]


def _path(path, condition, events, batches, lookup):
    key = f"{path}-{condition}"
    _require(type(events) is list and len(events) == 5, f"Missing generations in {key}")
    current, bank = INITIAL, []
    for i, event in enumerate(events):
        tag = f"{key} G{i+1}"
        _require(type(event) is dict and set(event) == {
            "slot", "before", "error", "proposal", "retained", "gate", "scores",
            "gate_action", "action"}, f"Malformed event at {tag}")
        proposal, failure = event["proposal"], event["error"]
        _require((failure is None and type(proposal) is dict)
                 or (type(failure) is str and failure and proposal is None),
                 f"Invalid failure at {tag}")
        candidate = current if failure else proposal
        _require(set(candidate) == set(INITIAL) and all(type(v) is list for v in candidate.values()),
                 f"Invalid operator at {tag}")
        # Also bounds-check a first-generation gate with an empty challenge bank.
        check_lineage.gate(candidate["gate"], [0, 0], [0, 0])
        acting = FIXED if condition == "fixed" else current["gate"]
        _compare(event["before"], current, f"incumbent at {tag}")
        _compare(event["gate"], acting, f"acting gate at {tag}")
        scores = event["scores"]
        _require(type(scores) is list and len(scores) == 3, f"Bad A/B/C count at {tag}")

        def measure(index):
            batch = batches[3*i+index]
            ids = [(y, t) for y in YEARS for t in batch[y]]
            result = _batch(current, candidate, bank, ids, lookup)
            _compare(scores[index], result, f"batch {'ABC'[index]} at {tag}")
            return _signals(result)

        forced = "failed" if failure else "initialize" if i == 0 else None
        a = measure(0)
        entered = [check_lineage.gate(acting, vector, [0]*16) != "R" for vector in a]
        b = measure(1)
        votes = _grants(acting, a, b, forced)
        if not forced:
            _require(entered == [v != "R" for v in votes], f"Admission changed at {tag}")
        _compare([event["action"], event["gate_action"]], votes, f"independent votes at {tag}")
        selected = [candidate if v in ("initialize", "A") else current for v in votes]
        successor = {k: selected[int(k == "gate")][k] for k in INITIAL}
        _compare(event["retained"], successor, f"retained components at {tag}")
        measure(2)
        bank.append((current, candidate))
        current = successor


def _history_row(event, index, rotation):
    """Rebuild only the information visible to the next proposal, without text."""
    scores = event["scores"]
    common = [event["action"], event["gate_action"], event["proposal"],
              sum(b["details"]["shifts"] for b in scores),
              [round(sum(b["saving"])/57600, 3) for b in scores],
              [round(sum(b["supervision"]["saving"])/(230400*index), 3)
               for b in scores] if index else None]
    if rotation is None:  # blind
        return common
    for i in range(3):
        k = "RAW"[(i+rotation) % 3]
        stats = Counter()
        for b in scores:
            stats.update(b["details"]["by_action"][k])
        n = stats["n"]
        common.append([n, stats["mistakes"], round(stats["z"]/(100*n), 2) if n else None,
                       round(stats["loss"]/(200*n), 2) if n else None])
        m, wrong, loss, changed = map(sum, zip(*(b["supervision"]["by_action"][k]
                                               for b in scores), strict=True))
        common.append([m, wrong, round(loss/(14400*m), 3) if m else None, changed])
    return common


def _shared(histories, p, rotations):
    past = {arm: [] for arm in CONDITIONS}
    for i in range(5):
        slots, contexts = {}, {}
        for arm in CONDITIONS:
            step = histories[f"{p}-{arm}"][i]
            signature = _canonical([step["before"], past[arm]])
            slot = step["slot"]
            if (contexts.setdefault(slot, signature) != signature
                    or slots.setdefault(signature, slot) != slot):
                return False
            if i < 4:
                shift = None if arm == "blind" else rotations[i] if arm == "mixed" else 0
                past[arm].append(_history_row(step, i, shift))
    return True


def _receipts(ledger, seed):
    """Check physical vs logical assignments using ledger metadata alone."""
    if seed is not None:
        _require(type(seed) is str and len(seed) == 64 and bytes.fromhex(seed).hex() == seed,
                 "Invalid allocation seed")
    histories, usage, assignments = (ledger[k] for k in ("histories", "usage", "assignments"))
    _require(type(assignments) is list and len(assignments) == 5 and type(usage) is dict,
             "Missing physical assignments")
    used = {}
    for g, slots in enumerate(assignments, 1):
        order = list(product(PATHS, CONDITIONS))
        if seed is not None:
            order.sort(key=lambda row: _hash("vf-lineage-v1", seed, g, *row))
        owners = {f"g{g}-p{p:02}-{arm}": (p, arm) for p, arm in order}
        _require(type(slots) is list and all(type(x) is str and x in owners for x in slots)
                 and len(slots) == len(set(slots)), f"Invalid physical slots at G{g}")
        seen = []
        for p, arm in order:
            event = histories[f"{p}-{arm}"][g-1]
            slot = event["slot"]
            _require(type(slot) is str and slot in slots and owners[slot][0] == p,
                     f"Incorrect logical assignment at G{g}")
            if slot not in seen:
                seen.append(slot)
                if seed is not None:
                    _require(owners[slot] == (p, arm), "Wrong first-use owner")
            payload = _canonical([event["proposal"], event["error"]])
            _require(used.setdefault(slot, payload) == payload, "Inconsistent shared response")
            _require(slot in usage and type(usage[slot]) is dict and "error" in usage[slot]
                     and event["error"] == usage[slot]["error"], "Inconsistent delivery status")
        _require(seen == slots if seed is not None else set(seen) == set(slots),
                 f"Changed physical order or allocation at G{g}")
        for slot in slots:
            p, owner = owners[slot]
            _require(histories[f"{p}-{owner}"][g-1]["slot"] == slot, "Slot owner mismatch")
        _require(any(usage[s]["error"] is None for s in slots), "Wholly failed generation")
    _require(set(used) == set(usage), "Unexpected physical usage")
    for row in usage.values():
        fields = ("input_tokens", "output_tokens", "total_tokens", "cached_input_tokens",
                  "reasoning_output_tokens")
        i, o, total, cached, reasoning = [row.get(k) for k in fields]
        _require(all(v is None or type(v) is int and v >= 0 for v in (i, o, total, cached, reasoning))
                 and total == (None if i is None or o is None else i+o)
                 and (i is None or cached is None or cached <= i)
                 and (o is None or reasoning is None or reasoning <= o), "Inconsistent token usage")
    for p in PATHS:
        rotations = (product((1, 2), repeat=4) if seed is None
                     else [[1+_hash(seed, p, i)[0] % 2 for i in range(4)]])
        _require(any(_shared(histories, p, r) for r in rotations),
                 f"Identical contexts and shared slots disagree on path {p}")


def verify(plan, prior, ledger, seed=None):
    """Check complete development accounting. Supply seed for exact allocation order.

    Without seed the mixed condition must be explained by a consistent series of
    permitted label rotations, but no specific rotation or order is asserted.
    """
    _require(type(ledger) is dict and set(ledger) == {"histories", "assignments", "usage"},
             "Incomplete development ledger")
    histories = ledger["histories"]
    _require(type(histories) is dict and set(histories) == {
        f"{p}-{arm}" for p in PATHS for arm in CONDITIONS}, "Incomplete lineage set")
    data, batches = _panels(plan, prior)

    @lru_cache(maxsize=None)
    def lookup(key, year, topic):
        return _group(dict(zip(INNER, key, strict=True)), prior, data[year][topic])

    for path in PATHS:
        for arm in CONDITIONS:
            _path(path, arm, histories[f"{path}-{arm}"], batches[str(path)], lookup)
    _receipts(ledger, seed)
    events = [event for path in histories.values() for event in path]
    rows = [s for e in events for s in e["scores"]]
    branch = {k: sum(row["details"]["by_action"][k]["n"] for row in rows) for k in "RAW"}
    windows = {k: sum(row["supervision"]["by_action"][k][0] for row in rows) for k in "RAW"}
    total = sum(len(b["saving"]) for b in rows)
    _require(total == 11520 and sum(branch.values()) == 207360 and sum(windows.values()) == 23040,
             "Development opportunity totals changed")
    return dict(paths=12, lineages=len(histories), logical=len(events), physical=len(ledger["usage"]),
                logical_failures=sum(bool(e["error"]) for e in events),
                physical_failures=sum(bool(u["error"]) for u in ledger["usage"].values()),
                allocation_seed_checked=seed is not None, batches=len(rows),
                credit_pairs=total, ranking_opportunities=branch, supervisor_windows=windows,
                ranking_actions=dict(Counter(e["action"] for e in events)),
                gate_actions=dict(Counter(e["gate_action"] for e in events)),
                separate_decisions=sum(e["action"] != e["gate_action"] for e in events))
