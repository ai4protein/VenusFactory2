"""Independent reconstruction of the numerical development ledger.

No collector, policy implementation, external observations or receipt files
are accessed. The audit checks the decisions implied by the supplied programs,
success flags, development batches and shared request identities.
"""
from __future__ import annotations

from collections import Counter
from itertools import combinations
import json


ARMS = ("inherit", "reset", "inherit_state", "reset_state")
CHAINS = range(1, 7)
ROUNDS = range(1, 6)
INITIAL = dict(seed=[50, 0], direction=[0, 0], regions=[], window=1)
BLOCK = 16*6*78
STEPS = (0, -1, 1, -2, 2)
ACTIONS = ("initialize", "accept", "reject", "rollback", "failed")
TOKENS = ("input_tokens", "output_tokens", "total_tokens", "cached_input_tokens",
          "reasoning_output_tokens")


def _check(condition, message):
    if not condition:
        raise ValueError(message)


def _key(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _program(p):
    _check(isinstance(p, dict) and set(p) == set(INITIAL)
           and type(p["window"]) is int and 1 <= p["window"] <= 4
           and type(p["regions"]) is list and len(p["regions"]) <= 4, "Invalid generator")
    for vector, size in [(p["seed"], 2), (p["direction"], 2), *((r, 6) for r in p["regions"])]:
        _check(type(vector) is list and len(vector) == size
               and all(type(v) is int and abs(v) <= 10000 for v in vector), "Invalid vector")
    _check(0 <= p["seed"][0] <= 100 and abs(p["direction"][0]) <= 100
           and all(a <= b and u <= v for a, b, u, v, _, _ in p["regions"])
           and (any(p["direction"]) or any(row[-1] for row in p["regions"])), "Invalid search")


def _compress(block):
    """For fixed x,y the action is constant. Keep count and both tails of z."""
    _check(isinstance(block, dict), "Missing batch")
    n, cells = 0, {}
    for xyz, count in block.items():
        _check(type(xyz) is tuple and len(xyz) == 3
               and all(type(v) is int and abs(v) <= 10000 for v in xyz)
               and type(count) is int and count > 0, "Invalid observation")
        x, y, z = xyz
        n += count
        if x > 0:
            row = cells.setdefault((x, y), [0, 0, 0])
            row[0] += count
            row[1] += count*max(0, z)
            row[2] += count*max(0, -z)
    _check(n == BLOCK, "Incorrect development opportunity count")
    return [(x, y, *v) for (x, y), v in cells.items()]


def _continue(rule, x, y):
    threshold = rule["cut"] + sum(d for l, r, lo, hi, d in rule["regions"]
                                  if l <= x <= r and lo <= y <= hi)
    return 100*(y-threshold) + rule["carry"]*(x-y) > 0


def _cost(rule, block):
    return sum(neg if _continue(rule, x, y) else pos for x, y, _, pos, neg in block)


def _fit(p, completed):
    scores, rules = [], []
    for step in STEPS:
        weight = p["seed"][0]+step*p["direction"][0]
        regions = [[*row[:4], row[4]+step*row[5]] for row in p["regions"]]
        rule = dict(carry=max(0, min(weight, 100)), cut=p["seed"][1]+step*p["direction"][1],
                    regions=regions)
        if not completed:
            return dict(rule=rule, step=0, scores=None)
        rules.append(rule)
        scores.append(sum(_cost(rule, block) for block in completed[-3*p["window"]:]))
    i = min(range(len(STEPS)), key=scores.__getitem__)
    return dict(rule=rules[i], step=STEPS[i], scores=scores)


def _cells(rules, blocks):
    rows = [[0]*7 for _ in range(3)]
    for rule, block in zip(rules, blocks, strict=True):
        for x, y, n, pos, neg in block:
            row = rows[0 if y < 0 else 2 if y > 0 else 1]
            row[0] += n
            row[1] += x*n
            row[2] += y*n
            row[3] += pos-neg
            if _continue(rule, x, y):
                row[4] += n
                row[5] += neg
            else:
                row[6] += pos
    return rows


def _select(generation, failed, a, b):
    if failed:
        return "failed"
    if generation == 1:
        return "initialize"
    if a <= 0:
        return "reject"
    return "accept" if a+b > 0 else "rollback"


def _event(g, parent, incumbent, proposed, proposal, error, blocks, slot):
    old = incumbent["rule"]
    new = old if error else proposal["rule"]
    a, b, c = blocks
    da = _cost(old, a)-_cost(new, a)
    db = _cost(old, b)-_cost(new, b)
    action = _select(g, error is not None, da, db)
    installed = action in ("initialize", "accept")
    trial = installed or action == "rollback"
    # The first use of C is deliberately below the complete selector.
    parent_loss, offer_loss = _cost(old, c), _cost(new, c)
    dc = parent_loss-offer_loss
    applied = (old, new if trial else old, new if installed else old)
    event = dict(slot=slot, before=parent, incumbent=incumbent, proposed=proposed,
                 proposal=proposal, action=action, gains=[da, db, dc], error=error,
                 retained=proposed if installed else parent, cells=_cells(applied, blocks))
    actual = offer_loss if installed else parent_loss
    avoidable = actual-min(offer_loss, parent_loss)
    return event, dict(slot=slot, action=action, error=error, gains=[da, db, dc],
                       parent_c=parent_loss, proposal_c=offer_loss, actual_c=actual,
                       saved_c=parent_loss-actual, avoidable_c=avoidable,
                       withdrawal_c=-dc if action == "rollback" else 0)


def _usage(items):
    counters = {}
    for k in TOKENS:
        known = [row[k] for row in items if row.get(k) is not None]
        counters[k] = dict(known_sum=sum(known) if known else None, missing=len(items)-len(known))
    return dict(attempts=len(items), failures=sum(bool(v["error"]) for v in items),
                tokens=counters)


def _verify_usage(usage, deliveries):
    _check(isinstance(usage, dict) and set(usage) == set(deliveries), "Physical request coverage")
    for slot, row in usage.items():
        _check(isinstance(row, dict) and "error" in row and row["error"] == deliveries[slot][0],
               "Delivery status "+slot)
        for k in TOKENS:
            x = row.get(k)
            _check(x is None or type(x) is int and x >= 0, "Invalid token count "+slot)
        i, o = row.get("input_tokens"), row.get("output_tokens")
        _check(row.get("total_tokens") == (None if i is None or o is None else i+o),
               "Token total "+slot)
        for key, maximum in (("cached_input_tokens", i), ("reasoning_output_tokens", o)):
            _check(row.get(key) is None or maximum is None or row[key] <= maximum,
                   "Token subset "+slot)


def _replay(histories, batches):
    _check(isinstance(batches, dict) and set(batches) == set(CHAINS)
           and all(type(c) is int and len(batches[c]) == 15 for c in batches), "Development paths")
    expected = {f"{c}-{a}" for c in CHAINS for a in ARMS}
    _check(isinstance(histories, dict) and set(histories) == expected
           and all(isinstance(v, list) and len(v) == 5 for v in histories.values()), "History shape")
    checked = {name: [] for name in sorted(expected)}
    decisions = {name: [] for name in sorted(expected)}
    deliveries = {}
    for c in CHAINS:
        blocks = [_compress(v) for v in batches[c]]
        for g in ROUNDS:
            past, fresh = blocks[:3*(g-1)], blocks[3*(g-1):3*g]
            fits, links = {}, {}

            def fit(program):
                key = _key(program)
                if key not in fits:
                    fits[key] = _fit(program, past)
                return fits[key]

            shift = (c+g) % 4
            for arm in ARMS[shift:] + ARMS[:shift]:
                name = f"{c}-{arm}"
                path = checked[name]
                recorded = histories[name][g-1]
                _check(isinstance(recorded, dict) and {"error", "proposed"} <= recorded.keys(),
                       "Incomplete decision "+name)
                parent = (path[0 if arm.startswith("reset") else -1]["retained"]
                          if path else INITIAL)
                incumbent = fit(parent)
                feedback = [] if arm.endswith("_state") else [
                    (row["action"], row["cells"], row["gains"]) for row in path]
                # Chain and generation are fixed within this prompt equivalence class.
                signature = _key([parent, incumbent["step"], feedback])
                slot = links.setdefault(signature, f"g{g}-c{c}-{arm}")
                error, proposed = recorded["error"], recorded["proposed"]
                if error is None:
                    _program(proposed)
                else:
                    _check(type(error) is str and error.strip() and proposed is None,
                           "Ambiguous failure "+slot)
                delivery = error, _key(proposed)
                _check(deliveries.setdefault(slot, delivery) == delivery, "Linked decisions "+slot)
                event, info = _event(g, parent, incumbent, proposed,
                                     None if error else fit(proposed), error, fresh, slot)
                _check(_key(event) == _key(recorded), f"Decision mismatch {name} G{g}")
                info.update(previous_failure=bool(path and path[-1]["error"]),
                            prior_failures=sum(bool(x["error"]) for x in path),
                            failures_in_prompt=sum(x[0] == "failed" for x in feedback))
                path.append(event)
                decisions[name].append(info)
    return checked, decisions, deliveries


def _losses(rows, denominator):
    values = {field+"_pp": sum(row[field] for row in rows)/(100*denominator)
              for field in ("parent_c", "proposal_c", "actual_c", "saved_c",
                            "avoidable_c", "withdrawal_c")}
    return dict(n=len(rows), positive=sum(r["gains"][2] > 0 for r in rows),
                negative=sum(r["gains"][2] < 0 for r in rows),
                tied=sum(r["gains"][2] == 0 for r in rows if not r["error"]), **values)


def _stage(rows, g, usage):
    denom = BLOCK*len(rows)
    actions = {action: [r for r in rows if r["action"] == action] for action in ACTIONS}
    errors = {k: sum(v["avoidable_c"] > 0 for v in actions[a]) for k, a in
              (("false_accept", "accept"), ("false_reject", "reject"), ("false_rollback", "rollback"))}
    return dict(generation=g, **_losses(rows, denom), failures=len(actions["failed"]),
                prior_failure_paths=sum(bool(r["prior_failures"]) for r in rows),
                previous_failure_paths=sum(r["previous_failure"] for r in rows),
                exposed_paths=sum(bool(r["failures_in_prompt"]) for r in rows),
                exposed_failures=sum(r["failures_in_prompt"] for r in rows),
                actions={k: _losses(v, denom) for k, v in actions.items()}, errors=errors,
                usage=_usage([usage[r["slot"]] for r in rows]))


def _pairs(left, right, checked, decisions, g):
    comparable = Counter(both_valid=0, same_parent=0, same_fitted_rule=0, same_request=0,
                         matched_distinct=0, one_failed=0, both_failed=0)
    gains, valid, matched = [], [], []
    for c in CHAINS:
        l, r = f"{c}-{left}", f"{c}-{right}"
        a, b = checked[l][g-1], checked[r][g-1]
        difference = decisions[r][g-1]["actual_c"]-decisions[l][g-1]["actual_c"]
        gains.append(difference)
        shared = a["slot"] == b["slot"]
        comparable["same_request"] += int(shared)
        if a["error"] or b["error"]:
            comparable["both_failed" if a["error"] and b["error"] else "one_failed"] += 1
            continue
        valid.append(difference)
        comparable["both_valid"] += 1
        comparable["same_parent"] += int(a["before"] == b["before"])
        comparable["same_fitted_rule"] += int(a["incumbent"]["rule"] == b["incumbent"]["rule"])
        if a["before"] == b["before"] and not shared:
            comparable["matched_distinct"] += 1
            matched.append(difference)

    def gain(items):
        return sum(items)/(100*BLOCK*len(items)) if items else None

    return dict(generation=g, **comparable, all_gain_pp=gain(gains),
                valid_gain_pp=gain(valid), matched_gain_pp=gain(matched))


def audit(ledger, batches):
    """Verify the 120 logical decisions and summarize delayed terminal losses.

    Per-action effects use the full arm-round denominator so their contributions
    add. A positive paired gain favors the left arm. Raw per-decision costs are
    integer basis-point sums. Token totals over physical requests count each once.
    """
    checked, decisions, deliveries = _replay(ledger["histories"], batches)
    usage = ledger["usage"]
    _verify_usage(usage, deliveries)
    real = list(usage.values())
    counts = dict(physical=_usage(real),
                  by_generation=[_usage([v for k, v in usage.items() if k.startswith(f"g{g}-")])
                                 for g in ROUNDS])
    arms = {a: [_stage([decisions[f"{c}-{a}"][g-1] for c in CHAINS], g, usage)
                for g in ROUNDS] for a in ARMS}
    pairs = {a+"_vs_"+b: [_pairs(a, b, checked, decisions, g) for g in ROUNDS]
             for a, b in combinations(ARMS, 2)}
    return dict(panel=dict(chains=6, generations=5, logical=120, physical=len(real), block=BLOCK),
                usage=counts, arms=arms, pairs=pairs, decisions=decisions,
                scope="Development only. C is observed after selection. Terminal loss on trials "
                      "is divided by all batch opportunities. Avoidable loss compares the chosen "
                      "rule with the better C alternative on the same batch. Failures substitute "
                      "the incumbent. Initialization is separate from later selection errors. "
                      "Arm usage can share requests. Only physical totals deduplicate them.")
