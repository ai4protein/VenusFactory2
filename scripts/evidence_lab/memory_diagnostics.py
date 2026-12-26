"""Separate search, admission, fallback and exposure to memory on sealed paths."""
from __future__ import annotations

import argparse
from collections import Counter
from math import gcd, isclose

from . import run_memory as run

dm = run.dm
COUNTERS = ("total_tokens", "input_tokens", "output_tokens", "cached_input_tokens", "reasoning_output_tokens")
CHOICES = ("accept", "reject", "rollback")


def accounting(calls):
    """Missing values remain unknown. A shared request is charged only once."""
    result = {}
    for name in ("shared", *dm.ARMS, "all"):
        group = [v for k, v in calls.items() if name == "all" or k.endswith("-"+name)]
        usage, unknown = {}, {}
        for k in COUNTERS:
            known = [v[k] for v in group if v[k] is not None]
            usage[k] = sum(known) if known else None
            unknown[k] = len(group) - len(known)
        result[name] = dict(slots=len(group), usage=usage, unknown=unknown,
                            seconds=sum(v["seconds"] for v in group),
                            reconnect_notices=sum(v["reconnections"] or 0 for v in group),
                            https_fallbacks=sum(v["https_retry"] is True for v in group),
                            versions=dict(Counter(v["version"] or "unknown" for v in group)),
                            errors=dict(Counter(v["error"] for v in group if v["error"])))
    return result


def classify(action, value):
    if value == 0:
        return "neutral_"+action
    if action == "accept":
        return "beneficial_accept" if value > 0 else "false_accept"
    return ("correct_" if value < 0 else "false_")+action


def decompose(rows, kind):
    """Losses against each proposal's own comparator. Missing alternatives count as no change."""
    made = [v for v in rows if not v["error"]]
    observations = [(v[kind+"_decision"], v[kind+"_gain"]) for v in made]
    counts = Counter(classify(action, gain) for action, gain in observations)
    denom = len(rows)
    totals = dict(
        proposed=sum(g for a, g in observations),
        potential=sum(max(g, 0) for a, g in observations),
        rejected=sum(max(g, 0) for a, g in observations if a == "reject"),
        reversed=sum(max(g, 0) for a, g in observations if a == "rollback"),
        harmed=sum(max(-g, 0) for a, g in observations if a == "accept"),
        realized=sum(g for a, g in observations if a == "accept"))
    if not isclose(totals["realized"], totals["potential"]-totals["rejected"]
                   -totals["reversed"]-totals["harmed"], abs_tol=1e-10):
        raise ValueError("Admission losses failed to reconcile")
    return dict(slots=denom, failed=denom-len(made), counts=dict(counts),
                pp={k: x/denom for k, x in totals.items()})


def effects(result):
    output = {}
    for arm in dm.ALL:
        stages = []
        by_chain = [result["alternatives"][f"{i}-{arm}"] for i in run.CHAINS]
        summary = result["results"]["arms"][arm]
        for j, rows in enumerate(zip(*by_chain, strict=True)):
            terms = {label: decompose(rows, label) for label in ("rule", "return", "rank")}
            realized = terms["rule"]["pp"]["realized"]
            retained = terms["return"]["pp"]["realized"] + terms["rank"]["pp"]["realized"]
            if (not isclose(summary["risk"]["adjacent_gain_pp"][j], realized, abs_tol=1e-10)
                    or not isclose(summary["quality"]["adjacent_gain_pp"][j], retained, abs_tol=1e-10)):
                raise ValueError("Observed trajectory and proposed changes differ")
            stages.append(terms)
        output[arm] = dict(stages=stages, after_g1={
            label: decompose([v for path in by_chain for v in path[1:]], label)
            for label in ("rule", "return", "rank")})
    return output


def response_signature(weights):
    divisor = gcd(*weights)
    return tuple(x//divisor for x in weights)


def exposure(paths, data, design):
    """Is the experience-dependent signal present before a model receives the prompt?"""
    stages = []
    histories = {}
    for c in run.CHAINS:
        blocks, _ = run.panel.prepare(data, design, c)
        path = paths[c, "record"]
        for g in range(2, 6):
            prefix, panels = path[:g-1], blocks[:3*(g-1)]
            recorded, replayed = [dm.memory(c, a, prefix, panels, design["menu"])
                                  for a in ("record", "replay")]
            changed = sum(u[k]["action"] != v[k]["action"]
                          for u, v in zip(recorded["decisions"], replayed["decisions"], strict=True)
                          if not u.get("failed") for k in ("upgrade", "rank", "anchor_check"))
            histories[c, g] = (int(recorded != replayed), changed)
    for g in range(2, 6):
        stages.append(dict(generation=g, different_inputs=sum(histories[c, g][0] for c in run.CHAINS),
                           changed_past_actions=sum(histories[c, g][1] for c in run.CHAINS)))
    fixed = {response_signature(w) for w in dm.BANK}
    search = {}
    for arm in dm.ALL:
        rows = [row for c in run.CHAINS for row in paths[c, arm][1:]]
        choices = [response_signature(row["proposal"]["weights"]) for row in rows if not row["error"]]
        search[arm] = dict(valid=len(choices), distinct_weights=len(set(choices)),
                           outside_bank=sum(sig not in fixed for sig in choices),
                           distinct_outside=len(set(choices)-fixed),
                           retained_outside=sum(response_signature(paths[c, arm][-1]["after"]["weights"])
                                                not in fixed for c in run.CHAINS))
    return dict(same_path_diagnostics=stages, post_shared_search=search)


def external(paths, design, transfer, grades, *, strict):
    data = run.panel.Panel(transfer, source="expert", strict=strict)
    anchor, menu = design["anchor"], design["menu"]
    triples = grades["triples"]
    panel = [v for group in triples for t in data.common(group, anchor, menu) for v in t]
    total = len(panel)*100
    refs = dict(always_retain=sum(max(z, 0) for x, y, z in panel)/total,
                always_replace=sum(max(-z, 0) for x, y, z in panel)/total,
                average=sum(dm.gate.loss(dm.gate.act(dm.START, x, y), z) for x, y, z in panel)/total)
    reports = {}
    final = {}
    for arm in dm.ALL:
        steps = []
        previous = None
        for g in range(6):
            rules = [dm.START if g == 0 else paths[c, arm][g-1]["after"]["rule"] for c in run.CHAINS]
            actions, losses, costs, counts = [], [], Counter(), Counter()
            for rule in rules:
                for x, y, z in panel:
                    action = dm.gate.act(rule, x, y)
                    loss = dm.gate.loss(action, z)
                    actions.append(action)
                    losses.append(loss)
                    costs[action] += loss
                    counts[action] += int(loss > 0)
            burden = {label: costs[label]/(total*len(rules)) for label in CHOICES}
            if not isclose(sum(burden.values()), grades["results"]["arms"][arm]["risk"]["trajectory"][g],
                           abs_tol=1e-10):
                raise ValueError("Components do not recover endpoint")
            item = dict(false_cost_pp=burden, errors={label: counts[label] for label in CHOICES},
                        actions=dict(Counter(actions)))
            if previous:
                item["changes"] = changes(previous, (actions, losses))
            steps.append(item)
            previous = actions, losses
        reports[arm] = steps
        final[arm] = previous
    paired = {arm: changes(final[arm], final["record"]) for arm in dm.ALL if arm != "record"}
    return dict(controls=refs, stages=reports, relative_to_record=paired)


def changes(old, new):
    actions = list(zip(old[0], new[0], strict=True))
    costs = list(zip(old[1], new[1], strict=True))
    return dict(n=len(actions), actions=sum(a != b for a, b in actions),
                choices=sum((a == "accept") != (b == "accept") for a, b in actions),
                better=sum(a > b for a, b in costs), worse=sum(a < b for a, b in costs))


def run_check(base=run.BASE, *, write=False):
    run.verify(base/"locked.json", run.receipts.fingerprint(base), create=False)
    records = run.read(base/"decisions.json")
    results = run.read(base/"results.json")
    if results["transfer"] != run.inputs(base/"transfer.json"):
        raise ValueError("External counts changed")
    design = run.read(base/"dispatch.json")["design"]
    paths = {(c, a): records["histories"][f"{c}-{a}"] for a in dm.ALL for c in run.CHAINS}
    development = run.panel.Panel(run.read(base/"development.json")["rows"], source="historical")
    transfer = run.read(base/"transfer.json")["rows"]
    out = dict(accounting=accounting(records["usage"]), exposure=exposure(paths, development, design))
    for label in ("graded", "strict"):
        out[label] = dict(effects=effects(results[label]), decisions=external(
            paths, design, transfer, results[label], strict=label == "strict"))
    run.verify(base/"diagnostics.json", out, create=write)
    print("Verified decisions, realized gains and error memory")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    run_check(write=cli.parse_args().write)
