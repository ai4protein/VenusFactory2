"""Descriptive checks on decision reach, gate substitution and proposal sharing."""
from __future__ import annotations

from collections import Counter
from fractions import Fraction
from itertools import permutations
from math import fsum, sqrt, isclose
from statistics import fmean

from scripts.evidence_lab import trial_transfer as t

CHAINS = t.scoring.CHAINS
CONTROLS = ("state", "shuffled", "zero", "empirical", "g1")
SLOTS = ("shared", *t.MODELS)


def _indicators(rule, x, y):
    return int(x > rule["gate"]), int(t.ACT(rule, x, y) == "accept")


def parts(a, k, cases):
    """Exact contrasts relative to k. Gate and withdrawal effects add to the net gain."""
    table = Counter()
    swap = dict(a, gate=k["gate"])
    for (x, y, z), n in cases.items():
        b, c = _indicators(a, x, y)
        r, s = _indicators(k, x, y)
        swapped = _indicators(swap, x, y)[1]
        table["n"] += n
        table["gate"] += n*(b-r)*(y+z)
        table["withdraw"] += n*((c-b)-(s-r))*z
        table["gain"] += n*((b-r)*y+(c-s)*z)
        table["same_gate_new_review"] += n*(swapped-s)*z
        table["record_observed_y_vs_y0"] += n*(c-_indicators(a, x, 0)[1])*z
        table["changed_offer"] += n*(b != r)
        table["changed_use"] += n*(c != s)
        table["zero_x"] += n*(x == 0)
        table["zero_xyz"] += n*(x == y == z == 0)
        label = (("neither", "control"), ("record", "both"))[b][r]
        table[label+"_n"] += n
        table[label+"_gain"] += n*((b-r)*y+(c-s)*z)
        if b and r and c != s:
            table["review_discordance"] += n
    return table


def report(table):
    n = table["n"]
    if not n:
        return None
    if (table["gain"] != table["gate"]+table["withdraw"]
            or table["gain"] != sum(table[s+"_gain"] for s in ("both", "neither", "record", "control"))):
        raise ValueError("Decision decomposition failed")
    labels = ("gain", "gate", "withdraw", "same_gate_new_review", "record_observed_y_vs_y0",
              "both_gain", "neither_gain", "record_gain", "control_gain")
    return dict(counts={k: table[k] for k in ("n", "changed_offer", "changed_use", "review_discordance",
                     "both_n", "neither_n", "record_n", "control_n", "zero_x", "zero_xyz")},
                pp={k: table[k]/(200*n) for k in labels})


def deletion(matrix):
    """Drop a judge, a supplier or the entire path. There are no diagonal pairs."""
    if set(matrix) != {(c, j) for c in CHAINS for j in CHAINS if c != j}:
        raise ValueError("Broken directed design")
    without = [[fmean(v for (c, j), v in matrix.items()
                      if (not judge or c != i) and (not supply or j != i)) for i in CHAINS]
               for judge, supply in ((True, False), (False, True), (True, True))]
    center = fmean(without[2])
    return dict(pp=fmean(matrix.values()), by_pair={f"{c}<-{j}": v for (c, j), v in matrix.items()},
                omit_judge=without[0], omit_supplier=without[1], omit_node=without[2],
                node_jackknife_se=sqrt(5/6*fsum((x-center)**2 for x in without[2])))


def _changes(histories):
    labels = {}
    for c in CHAINS:
        for arm in t.MODELS:
            for i, event in enumerate(histories[f"{c}-{arm}"]):
                if i == 0 and arm != "record":
                    continue
                p = event["before"]
                q = event["proposal"] or p
                labels[c, event["slot"]] = ("shared" if i == 0 else arm, t._rule(p), t._rule(q))
    if len(labels) != 78:
        raise ValueError("Incomplete bank")
    return labels


def external(histories, rows, results):
    """Separate each supplier's changes without treating orders as independent data."""
    rules, paths, _ = t._paths(histories)
    slots = _changes(histories)
    cases = {s: Counter() for s in slots}
    direct = Counter()
    for row in rows:
        for review in row["reviews"]:
            periods = [t._period(review[i:i+3], rules) for i in (0, 3, 6)]
            for loss in periods:
                direct.update(loss)
            for s, (_, p, q) in slots.items():
                cases[s].update(permutations(round(Fraction(v[p]-v[q], 180)) for v in periods))
    active = {}
    # Aggregate by unordered frequency only within the same directed path.
    for j in CHAINS:
        combined = Counter()
        for s in slots:
            if s[0] == j:
                combined.update(cases[s])
        active[j] = combined
    opponents = {}
    for k in CONTROLS:
        group = {s: Counter() for s in ("all", "distinct", "nonzero", *SLOTS)}
        matrix = {}
        for c in CHAINS:
            a = rules[paths["record", c][5]]
            control = rules[paths["record", c][1] if k == "g1" else paths[k, c][5]]
            seen = set()
            for j in CHAINS:
                if j != c:
                    v = parts(a, control, active[j])
                    group["all"].update(v)
                    matrix[c, j] = v["gain"]/(200*v["n"])
            for s, (arm, p, q) in slots.items():
                if s[0] == c:
                    continue
                v = parts(a, control, cases[s])
                group[arm].update(v)
                if (p, q) not in seen:
                    group["distinct"].update(v)
                    seen.add((p, q))
                group["nonzero"].update(parts(a, control,
                    {xyz: n for xyz, n in cases[s].items() if any(xyz)}))
        item = deletion(matrix)
        item["subgroups"] = {key: report(value) for key, value in group.items()}
        expected = results["statistics"]["contrasts"]["end_"+k]["pp"]
        if not isclose(item["pp"], expected, abs_tol=1e-11):
            raise ValueError("Supplier reconstruction failed")
        opponents[k] = item
    offers = {}
    for s, (arm, p, q) in slots.items():
        value = (direct[p]-direct[q])/(200*len(rows)*6*3*90)
        offers[s[1]] = dict(arm=arm, gain_pp=value, changed=q != p)
    return dict(contrasts=opponents, offers=offers)


def development(ledger):
    usage, paths = ledger["usage"], ledger["histories"]
    accounting = {}
    for arm in ("all", *SLOTS):
        batch = [r for k, r in usage.items() if arm == "all" or k.endswith("-"+arm)]
        missing, sums = {}, {}
        for key in ("input_tokens", "output_tokens", "total_tokens", "cached_input_tokens",
                    "reasoning_output_tokens", "seconds", "cost_usd", "reconnections", "https_retry"):
            valid = [r[key] for r in batch if type(r.get(key)) in (int, float, bool)]
            missing[key], sums[key] = len(batch)-len(valid), sum(valid) if valid else None
        accounting[arm] = dict(attempts=len(batch), missing=missing, totals=sums,
            status={k: dict(Counter(str(r.get(k)) for r in batch)) for k in ("version", "actual_model", "error")})
    stages = {}
    for a in t.HISTORY:
        stages[a] = []
        for i in range(5):
            events = [paths[f"{c}-{a}"][i] for c in CHAINS]
            ok = [e for e in events if not e["error"]]
            searches = [e["search"] for e in ok if "search" in e]
            stages[a].append(dict(
                actions=dict(Counter(e.get("action", "failed") for e in events)),
                changed=sum(e["before"] != e["after"] for e in ok),
                proposed_change=sum(e["before"] != e["proposal"] for e in ok),
                gate=[e["after"]["gate"] for e in events],
                steps=[s["step"] for s in searches],
                duplicates=sum(5-len({t._rule(r) for r in s["candidates"]}) for s in searches),
                costs_bp={k: sum(e["costs"][j] for e in ok) for j, k in enumerate(t.ERRORS)},
                signs=[e.get("gains") for e in events]))
    return dict(usage=accounting, stages=stages)
