"""Reconstruct development decisions from delivered programs and numerical batches.

No dependencies on the collectors, ranking policy, receipts or external panels.
"""
from __future__ import annotations

from collections import Counter
from fractions import Fraction
import json

ARMS = ("learn", "reset", "fixed", "state")
CHAINS = range(1, 7)
ROUNDS = range(1, 6)
STEPS = (0, -1, 1, -2, 2)
DEFAULT = [0, 50, 0]
INITIAL = dict(seed=[0, 0, 0, 50, 0, 0, 0], axis=[0]*7, judge=DEFAULT)
BOUNDS = [(0, 1200), (-3000, 3000), (-3000, 3000), (0, 100),
          (0, 1200), (-3000, 3000), (-3000, 3000)]
N = 1152
TOKENS = ("input_tokens", "output_tokens", "total_tokens", "cached_input_tokens",
          "reasoning_output_tokens")
ERRORS = ("false_reject", "false_accept", "false_rollback")
ACTIONS = ("initialize", "accept", "rollback", "reject", "failed")
INNER = ("comparisons", "tried", "kept", "refused_y", "refused_z", "trial_harm",
         "continuation_harm", "withdrawal_loss", "withdrawal_saving")


def _check(condition, message):
    if not condition:
        raise ValueError(message)


def _key(v):
    return json.dumps(v, sort_keys=True, allow_nan=False, separators=(",", ":"))


def _validate(program):
    _check(type(program) is dict and set(program) == set(INITIAL), "Program fields")
    for key, bounds in (("seed", BOUNDS), ("axis", [(-1200, 1200)]*7),
                        ("judge", [(-100, 100), (0, 100), (-100, 100)])):
        v = program[key]
        _check(type(v) is list and len(v) == len(bounds)
               and all(type(x) is int and lo <= x <= hi for x, (lo, hi) in zip(v, bounds)),
               "Invalid "+key)
    _check(any(program["axis"]), "Empty search")


def _batch(block):
    _check(isinstance(block, dict), "Expected frequency table")
    for key, n in block.items():
        _check(type(key) is tuple and len(key) == 4 and type(n) is int and n > 0
               and all(type(v) is int and abs(v) <= 10000 for v in key), "Invalid observation")
    _check(sum(block.values()) == N, "Incorrect batch size")


def _stage(rule, h, x, y):
    """0 refused, 1 withdrawn, 2 continued."""
    p, gate, d, weight, q, cut, e = rule
    if h*x < 0:
        gate += d
    if 100*(x-gate) + p*h <= 0:
        return 0
    if h*y < 0:
        cut += e
    return 2 if 100*(y-cut)+weight*(x-y)+q*h > 0 else 1


def _loss(rule, block):
    value = 0
    for (h, x, y, z), n in block.items():
        level = _stage(rule, h, x, y)
        value += n*(max(0, -y if level else y)+max(0, -z if level == 2 else z))
    return value


def _fit(program, past):
    if not past:
        return dict(step=0, rule=program["seed"], scores=None)
    scores, rules = [], []
    for step in STEPS:
        rule = [min(hi, max(lo, x+d*step))
                for x, d, (lo, hi) in zip(program["seed"], program["axis"], BOUNDS, strict=True)]
        rules.append(rule)
        scores.append(sum(_loss(rule, b) for b in past[-3:]))
    i = min(range(len(scores)), key=scores.__getitem__)
    return dict(step=STEPS[i], rule=rules[i], scores=scores)


def _feedback(rules, fresh):
    cells = [[0]*9 for _ in range(4)]
    for rule, block in zip(rules, fresh, strict=True):
        for (h, x, y, z), n in block.items():
            level = _stage(rule, h, x, y)
            row = cells[int(h >= 0) if x == 0 else 2+int(h*x >= 0)]
            row[0] += n
            if level == 0:
                row[3] += n*max(y, 0)
                row[4] += n*max(z, 0)
            else:
                row[1] += n
                row[5] += n*max(-y, 0)
                if level == 2:
                    row[2] += n
                    row[6] += n*max(-z, 0)
                else:
                    row[7] += n*max(z, 0)
                    row[8] += n*max(-z, 0)
    return cells


def _judge(judge, a, b):
    threshold, weight, cut = judge
    if threshold >= a:
        return "reject"
    if weight*(a-b) <= 100*(cut-b):
        return "rollback"
    return "accept"


def _error(action, c):
    if action == "accept" and c < 0:
        return "false_accept"
    if action in ("reject", "rollback") and c > 0:
        return "false_"+action
    return None


def _effects(action, b, c):
    kept = action in ("accept", "initialize")
    tried = kept or action == "rollback"
    saved_c = c if kept else 0
    saved_bc = saved_c+(b if tried else 0)
    return dict(saved_c=saved_c, saved_bc=saved_bc, avoidable_c=max(0, c)-saved_c,
                avoidable_bc=max(0, b)+max(0, c)-saved_bc)


def _event(g, slot, parent, old, offered, new, error, fresh):
    rule = old["rule"]
    change = new["rule"] if new else rule
    deltas, gains, losses = [], [], []
    for i, block in enumerate(fresh):
        if i == 2:
            # Close selection before even scoring C.
            action = ("failed" if error else "initialize" if g == 1
                      else _judge(parent["judge"], *gains))
        losses.append(_loss(rule, block))
        deltas.append(losses[-1]-_loss(change, block))
        gains.append(round(Fraction(deltas[-1], 2*N)))
    approved = action in ("initialize", "accept")
    retained = offered if approved else parent
    applied = [rule, change if approved or action == "rollback" else rule,
               change if approved else rule]
    cells = _feedback(applied, fresh)
    event = dict(slot=slot, before=parent, incumbent=old, proposed=offered, proposal=new,
                 action=action, gains=gains, deltas=deltas, error=error, retained=retained, cells=cells)
    raw = _effects(action, *deltas[1:])
    inner = dict(zip(INNER, map(sum, zip(*cells)), strict=True))
    actual = sum(losses)-raw["saved_bc"]
    _check(sum(inner[k] for k in INNER[3:8]) == actual, "Cost reconciliation")
    return event, dict(generation=g, slot=slot, error=error, action=action, gains=gains, deltas=deltas,
                       judge=parent["judge"], inner=inner, actual=actual, actual_c=losses[2]-raw["saved_c"],
                       raw=raw, rounded=_effects(action, *gains[1:]), selection_error=_error(action, gains[2]),
                       unrounded_error=_error(action, deltas[2]))


def _replay(histories, batches):
    expected = {f"{c}-{arm}" for c in CHAINS for arm in ARMS}
    _check(type(histories) is dict and set(histories) == expected
           and all(type(v) is list and len(v) == 5 for v in histories.values()), "History shape")
    _check(type(batches) is dict and set(batches) == set(CHAINS)
           and all(type(c) is int and len(batches[c]) == 15 for c in batches), "Batch shape")
    decisions, deliveries = {k: [] for k in sorted(expected)}, {}
    for c in CHAINS:
        blocks = batches[c]
        for block in blocks:
            _batch(block)
        for g in ROUNDS:
            links, fits = {}, {}
            past, fresh = blocks[:3*g-3], blocks[3*g-3:3*g]

            def fit(program):
                key = _key(program)
                if key not in fits:
                    fits[key] = _fit(program, past)
                return fits[key]

            for i in range(4):
                arm = ARMS[(i+c+g) % 4]
                name = f"{c}-{arm}"
                path = histories[name][:g-1]  # only previously verified events
                row = histories[name][g-1]
                _check(type(row) is dict and {"error", "proposed"} <= row.keys(), "Incomplete event")
                parent = (path[0 if arm == "reset" else -1]["retained"] if path else INITIAL)
                old = fit(parent)
                feedback = [] if arm == "state" else [
                    (event["action"], event["gains"], event["cells"]) for event in path]
                signature = _key([parent, old["rule"], feedback])
                slot = links.setdefault(signature, f"g{g}-c{c}-{arm}")
                error, offered = row["error"], row["proposed"]
                if error is None:
                    _validate(offered)
                else:
                    _check(type(error) is str and error.strip() and offered is None, "Ambiguous failure")
                delivered = (error, _key(offered))
                _check(deliveries.setdefault(slot, delivered) == delivered, "Linked delivery "+slot)
                event, info = _event(g, slot, parent, old, offered, None if error else fit(offered),
                                     error, fresh)
                if arm == "fixed":
                    event["retained"] = dict(event["retained"], judge=DEFAULT)
                _check(_key(event) == _key(row), f"Decision mismatch {name} G{g}")
                info.update(retained_judge=event["retained"]["judge"],
                            failures_in_prompt=sum(r[0] == "failed" for r in feedback),
                            prior_failures=sum(bool(r["error"]) for r in path))
                decisions[name].append(info)
    return decisions, deliveries


def _verify(usage, deliveries):
    _check(type(usage) is dict and set(usage) == set(deliveries), "Physical request coverage")
    for slot, row in usage.items():
        _check(type(row) is dict and "error" in row and row["error"] == deliveries[slot][0],
               "Failure mismatch "+slot)
        for key in TOKENS:
            value = row.get(key)
            _check(value is None or type(value) is int and value >= 0, "Token count "+slot)
        i, o = row.get("input_tokens"), row.get("output_tokens")
        _check(row.get("total_tokens") == (None if None in (i, o) else i+o), "Token total "+slot)
        for key, maximum in (("cached_input_tokens", i), ("reasoning_output_tokens", o)):
            _check(row.get(key) is None or maximum is None or row[key] <= maximum, "Token subset "+slot)


def _usage(rows):
    tokens = {}
    for k in TOKENS:
        known = [r[k] for r in rows if r.get(k) is not None]
        tokens[k] = dict(known_sum=sum(known) if known else None, missing=len(rows)-len(known))
    return dict(attempts=len(rows), failures=sum(bool(r["error"]) for r in rows), tokens=tokens)


def _summary(rows, usage):
    inner = {k: sum(r["inner"][k] for r in rows) for k in INNER}
    inner["loss_pp"] = sum(r["actual"] for r in rows)/(200*inner["comparisons"])
    inner["loss_c_pp"] = sum(r["actual_c"] for r in rows)/(200*N*len(rows))
    inner["net_withdrawal_pp"] = (inner["withdrawal_saving"]-inner["withdrawal_loss"])/(200*inner["comparisons"])
    outer = {}
    for action in ACTIONS:
        group = [r for r in rows if r["action"] == action]
        values = {}
        for key in ("saved_c", "saved_bc", "avoidable_c", "avoidable_bc"):
            denom = 100*len(rows)*(2 if key.endswith("_bc") else 1)
            values[key+"_pp"] = sum(r["raw"][key] for r in group)/(denom*2*N)
            values[key+"_rounded_pp"] = sum(r["rounded"][key] for r in group)/denom
        outer[action] = dict(n=len(group), **values)
    return dict(generation=rows[0]["generation"], inner=inner, actions=outer,
                errors={k: sum(r["selection_error"] == k for r in rows) for k in ERRORS},
                errors_unrounded={k: sum(r["unrounded_error"] == k for r in rows) for k in ERRORS},
                rounded_c_to_zero=sum(r["gains"][2] == 0 and r["deltas"][2] != 0 for r in rows),
                prior_failure_paths=sum(bool(r["prior_failures"]) for r in rows),
                exposed_paths=sum(bool(r["failures_in_prompt"]) for r in rows),
                usage=_usage([usage[r["slot"]] for r in rows]))


def _revisits(rows):
    history = []
    for row in rows:
        if not row["selection_error"]:
            continue
        a, b, c = row["gains"]
        later = []
        for successor in rows[row["generation"]:]:
            def replay(judge):
                action = _judge(judge, a, b)
                result = _effects(action, *row["deltas"][1:])
                return dict(judge=judge, action=action, changed=action != row["action"],
                            corrected=_error(action, c) is None,
                            c_gain_pp=(result["saved_c"]-row["raw"]["saved_c"])/(200*N),
                            bc_gain_pp=(result["saved_bc"]-row["raw"]["saved_bc"])/(400*N))

            later.append(dict(generation=successor["generation"], failed=bool(successor["error"]),
                              parent=replay(successor["judge"]), retained=replay(successor["retained_judge"])))
        history.append(dict(generation=row["generation"], action=row["action"], gains=row["gains"],
                            error=row["selection_error"], judge=row["judge"], later=later))
    return history


def audit(ledger, batches):
    """Audit a run_direct_review ledger without accessing any data sources."""
    _check(type(ledger) is dict and {"histories", "usage"} <= ledger.keys(), "Incomplete ledger")
    decisions, deliveries = _replay(ledger["histories"], batches)
    usage = ledger["usage"]
    _verify(usage, deliveries)
    logical = [usage[r["slot"]] for rows in decisions.values() for r in rows]
    counts = dict(physical=_usage(list(usage.values())), logical=_usage(logical),
                  by_generation=[_usage([v for k, v in usage.items() if k.startswith(f"g{g}-")])
                                 for g in ROUNDS])
    arms = {a: [_summary([decisions[f"{c}-{a}"][g-1] for c in CHAINS], usage)
                for g in ROUNDS] for a in ARMS}
    return dict(panel=dict(chains=6, generations=5, block=N, logical=len(logical), physical=len(usage)),
                usage=counts, arms=arms, decisions=decisions,
                revisits={k: _revisits(rows) for k, rows in decisions.items()},
                scope="Development only. Errors use the sign of rounded C after selection. "
                      "Initialization and failures are excluded from errors. Raw costs are summed basis "
                      "points. Inner costs cover A, B and C. Per-action savings relative to the parent "
                      "and avoidable losses relative to separate period maxima use full arm-round "
                      "denominators. Rounded figures use supervisor inputs. Revisits replay identical "
                      "observed A and B with each later parent and retained judge, including unchanged "
                      "and reset versions. Gains compare with the original decision on seen data. "
                      "Changes do not establish learning or transfer. Only physical usage deduplicates slots.")
