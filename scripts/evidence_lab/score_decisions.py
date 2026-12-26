"""Score both sealed experiments. All contrasts orient positive values towards learning."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import fmean

from . import analyze_feedback as stats
from . import decisions as exp

check, credit = exp.check, exp.credit
FLOOR = credit.FLOOR


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def numeric(table):
    return json.dumps(table, sort_keys=True, indent=2, allow_nan=False) + "\n"


def trial_info(h, g, arm):
    t = h["task"]
    return dict(slot=h["slot"], task="-".join(t[:2]), draw=t[2], generation=g, arm=arm,
                decision=h["decision"], mistake=h["mistake"], reason=h["reason"],
                **{stage + "_" + k: h[stage][k] for stage in ("gate", "audit", "feedback")
                   for k in ("year", "gain", "se", "previous", "selected")})


def score_decision(h, state):
    if h["error"]:
        return "failed"
    return credit.decide(state, h["parent"], h["gate"], h["audit"])


def regret(h, action):
    gain = h["feedback"]["gain"]
    return max(0.0, gain) - (gain if action == "accept" else 0.0)


def summary(items):
    """Use valid decisions for regret, non-ties for directional accuracy."""
    counts = Counter(item["mistake"] for item in items)
    valid = [i for i in items if i["decision"] != "failed"]
    n = len(valid) - counts["tie"]
    return dict(opportunities=len(items), valid=len(valid), failed=counts["failed"],
                **{x: sum(i["decision"] == x for i in valid) for x in ("accept", "reject", "rollback")},
                **{name: counts[name] for name in ("false_accept", "false_reject", "false_rollback", "tie", "correct")},
                accuracy=counts["correct"]/n if n else None,
                regret=fmean(i["regret"] for i in valid) if valid else None)


def components(rows, year, h):
    proposed = h["parent"] if h["error"] else h["proposed"]
    _, pairs = exp.engine.compare(rows, year, h["parent"], proposed)
    held = [r for r in rows if r.year == year]
    check([r.id for r in held] == [p["id"] for p in pairs], "Mismatched feedback articles")
    reductions = [exp.engine.squared(p["reference"] - p["label"]) -
                  exp.engine.squared(p["candidate"] - p["label"]) for p in pairs]
    check(abs(fmean(reductions) - h["feedback"]["gain"]) < 1e-12, "Changed feedback")
    return held, reductions


def shift(action, reference):
    return int(action == "accept") - int(reference == "accept")


def paired(items, vectors, comparison):
    """An oracle is unnecessary here because it cancels for the same proposal."""
    articles, gains = [], []
    for item in items:
        if item["decision"] == "failed":
            continue
        held, reductions = vectors[item["slot"]]
        weight = shift(item["decision"], item[comparison])
        articles.extend(held)
        gains.extend(weight * x for x in reductions)
    if not gains:
        return dict(articles=0, journals=0, reduction=None, se=None)
    # Equal sample sizes per slot. Clustering the entire repeated data by
    # journal sums the contributions for a repeated article within that journal.
    check(len(gains) % 300 == 0, "Expected 300 articles per decision")
    effect = exp.engine.estimate(articles, gains)
    return dict(articles=len({r.id for r in articles}), journals=effect["journals"],
                reduction=effect["gain"], se=effect["se"])


def describe(items, vectors):
    out = summary(items)
    changes = [i for i in items if i["decision"] != i["frozen"]]
    switches = [i for i in changes if shift(i["decision"], i["frozen"])]
    effects = [shift(i["decision"], i["frozen"]) * i["feedback_gain"] for i in switches]
    out.update(changed=len(changes), switches=len(switches),
               helped=sum(x > FLOOR for x in effects), hurt=sum(x < -FLOOR for x in effects),
               **paired(items, vectors, "frozen"))
    valid = [i["frozen_regret"] for i in items if i["decision"] != "failed"]
    if valid:
        check(abs(out["reduction"] - (fmean(valid)-out["regret"])) <= FLOOR, "Wrong decision sign")
    return out


def live(history, states, data):
    predict = stats.score_function(data)
    decisions, paths, vectors, checks, complete = {}, [], {}, {}, []
    for t in exp.series():
        founder, base_name = predict(t, 2025, exp.engine.FOUNDER)
        sample = [r for r in data[t[:2]] if r.year == 2025]
        for arm in exp.ARMS:
            prev = founder
            paths.append(dict(task="-".join(t[:2]), draw=t[2], arm=arm, generation=0,
                              slot="", selected=base_name, loss=fmean(prev), gain=0., proposal_gain=0.))
            for g, h in enumerate(history[t, arm], 1):
                slot = h["slot"]
                parent, _ = predict(t, 2025, h["parent"])
                check(prev == parent, "Broken parent chain")
                candidate = h["parent"] if h["error"] else h["proposed"]
                proposed, _ = predict(t, 2025, candidate)
                active, selected = predict(t, 2025, h["active"])
                check(active == (proposed if h["decision"] == "accept" else parent), "Broken rollback")
                prev = active
                gain = stats.difference(founder, active)
                raw = stats.difference(parent, proposed)
                vectors[t, arm, g] = sample, gain, raw, stats.difference(parent, active)
                paths.append(dict(task="-".join(t[:2]), draw=t[2], arm=arm, generation=g, slot=slot,
                                  selected=selected, loss=fmean(active), gain=fmean(gain), proposal_gain=fmean(raw)))
                other = score_decision(h, credit.initial())
                post = states[t[2]][g] if arm == "learning" else credit.initial()
                info = dict(**trial_info(h, g, arm), state_before=encoded(h["state_before"]),
                            state_after=encoded(post), frozen=other, regret=regret(h, h["decision"]),
                            frozen_regret=regret(h, other), active_gain=fmean(gain), proposal_gain=fmean(raw))
                complete.append(info)
                if slot in decisions:
                    check(g == 1 and arm == "frozen" and other == h["decision"], "Invalid sharing")
                    continue
                decisions[slot] = dict(info, arm="shared" if g == 1 else arm)
                checks[slot] = components(data[t[:2]], h["feedback"]["year"], h)
    sections = ["all", "A-pdf", "A-cited", "B-pdf", "B-cited", "draw-1", "draw-2", "draw-3"]
    contrasts = []
    for category in sections:
        for g, earlier in [(1, None), (2, None), (3, None), (4, None), (2, 1), (3, 2), (4, 3), (4, 2)]:
            item = dict(section=category, checkpoint=f"{g}-{earlier}" if earlier else str(g))
            for dimension, key in ((1, "active"), (2, "proposal")):
                def obs(task, k, side):
                    if side:
                        return vectors[task, side, k][dimension]
                    return stats.difference(vectors[task, "learning", k][dimension],
                                            vectors[task, "frozen", k][dimension])
                for side in (*exp.ARMS, None):
                    subset = []
                    for t in exp.series():
                        if stats.eligible(t, category):
                            values = obs(t, g, side)
                            if earlier:
                                values = stats.difference(values, obs(t, earlier, side))
                            subset.append((vectors[t, "learning", g][0], values))
                    effect = stats.combine(subset)
                    name = key + "_" + (side or "difference")
                    item.update(articles=effect["n"], journals=effect["journals"])
                    item[name], item[name + "_se"] = effect["gain"], effect["se"]
            contrasts.append(item)
    errors = []
    for arm in exp.ARMS:
        for g in (1, 2, 3, 4, "all"):
            subset = [r for r in complete if r["arm"] == arm and g in ("all", r["generation"])]
            errors.append(dict(arm=arm, generation=g, **describe(subset, checks)))
    return list(decisions.values()), paths, contrasts, errors


def transfer(probes, states, data):
    records, checks = [], {}
    for t in exp.series(True):
        trial = probes[t, "probe"][0]
        h = exp.evaluate(trial, data[t[:2]], credit.initial(), (2023, 2024, 2025))
        checks[trial["slot"]] = components(data[t[:2]], 2025, h)
        for d, snapshots in states.items():
            actions = [score_decision(h, state) for state in snapshots]
            for g, action in enumerate(actions):
                wrong = credit.classify(action, h["feedback"])
                records.append(dict(**trial_info(dict(h, decision=action, mistake=wrong,
                                                      reason=h["error"] or action), g, "probe"),
                                    learner=d, frozen=actions[0], previous=actions[max(0, g-1)],
                                    second=actions[2], regret=regret(h, action),
                                    frozen_regret=regret(h, actions[0])))
    groups = {"all": records}
    for key in ("task", "learner", "draw"):
        for val in sorted({i[key] for i in records}):
            groups[f"{key}-{val}"] = [i for i in records if i[key] == val]
    results = []
    for name, group in groups.items():
        for g in range(5):
            subset = [r for r in group if r["generation"] == g]
            row = dict(section=name, generation=g, proposals=len({r["slot"] for r in subset}),
                       **describe(subset, checks))
            for comparator in ("previous", "second"):
                result = paired(subset, checks, comparator)
                row["vs_" + comparator] = result["reduction"] if g >= 2 or comparator != "second" else None
                row["vs_" + comparator + "_se"] = result["se"] if g >= 2 or comparator != "second" else None
            results.append(row)
    return records, results

def usage(receipts, trials):
    rows = []
    by_name = {h["slot"]: h for h in trials}
    check(set(by_name) == set(receipts), "Incomplete receipts")
    for name, r in receipts.items():
        trial = by_name[name]
        summary_fields = ("requested", "effort", "version", "actual_model", "started", "finished", "seconds",
                          "exit", "error", "input_tokens", "cached_input_tokens", "output_tokens",
                          "reasoning_output_tokens", "total_tokens", "cost_usd", "reconnections", "https_retry")
        rows.append(dict(slot=name, group=name.rsplit("-", 1)[1], status=trial["reason"],
                         **{k: r.get(k) for k in summary_fields}))
    return rows


def accounting(rows):
    sums = {}
    for group, target in (("shared", 12), ("learning", 36), ("frozen", 36), ("probe", 12), ("all", 96)):
        chosen = [r for r in rows if group == "all" or r["group"] == group]
        check(len(chosen) == target, "Unbalanced budget")
        sums[group] = dict(calls=len(chosen), missing_usage=sum(r["total_tokens"] is None for r in chosen),
                           unknown_price=sum(r["cost_usd"] is None for r in chosen),
                           failed=sum(r["status"] not in ("reject", "rollback", "accept", "probe") for r in chosen))
        for field in ("input_tokens", "cached_input_tokens", "output_tokens", "reasoning_output_tokens",
                      "total_tokens", "reconnections"):
            values = [r[field] for r in chosen if r[field] is not None]
            sums[group][field] = sum(values) if values else None
    return sums


def tables(base=exp.BASE):
    other = base / "transfer"
    check(all((p / "locked.json").is_file() for p in (base, other)), "Both receipt sets must be sealed")
    history, states, receipts = exp.run(base)
    probes, _, more = exp.run(base, transfer=True)
    decisions, paths, contrasts, errors = live(history, states, exp.load(base, final=True))
    targets, effects = transfer(probes, states, exp.load(other, transfer=True, final=True))
    probe_trials = [dict(slot=h["slot"], reason=h["error"] or "probe") for (h,) in probes.values()]
    budget = usage(receipts, decisions) + usage(more, probe_trials)
    out = {"decisions.csv": decisions, "paths.csv": paths, "contrasts.csv": contrasts, "errors.csv": errors,
           "transfer/decisions.csv": targets, "transfer/contrasts.csv": effects, "usage.csv": budget}
    return {**{name: stats.as_csv(rows) for name, rows in out.items()},
            "accounting.json": numeric(accounting(budget)), "states.json": numeric(states)}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--directory", type=Path, default=exp.BASE)
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    outputs = tables(args.directory)
    if args.write:
        check(not any((args.directory / name).exists() for name in outputs), "Refuse to overwrite prior outputs")
    for name, text in outputs.items():
        path = args.directory / name
        if args.write:
            with path.open("x", encoding="utf8", newline="\n") as stream:
                stream.write(text)
        else:
            check(path.read_text(encoding="utf8") == text, f"Mismatch in {name}")
        print("verified", name)
