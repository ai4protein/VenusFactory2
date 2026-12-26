"""Final scoring only after all model attempts have been locked. No provider calls."""
from __future__ import annotations

import argparse
import csv
from functools import lru_cache
import io
import json
from pathlib import Path
import statistics as stats

if __package__:
    from . import run_feedback as runner
else:
    import run_feedback as runner

fb, check = runner.fb, runner.check

engine = fb.engine
SECTIONS = ("all", "A-references", "A-supplement", "B-references", "B-supplement", "draw-1", "draw-2")


def combine(pairs):
    """Average repeated article contributions before clustering across journals."""
    sample = {}
    for rows, values in pairs:
        for row, x in zip(rows, values, strict=True):
            old, terms = sample.setdefault(row.id, (row, []))
            check(old.journal == row.journal, "Conflicting journals")
            terms.append(x)
    check(len({len(v) for _, v in sample.values()}) == 1, "Unbalanced repeated measurements")
    return engine.estimate([r for r, _ in sample.values()], [stats.fmean(v) for _, v in sample.values()])


def difference(first, second):
    return tuple(a-b for a, b in zip(first, second, strict=True))


def score_function(data):
    @lru_cache(maxsize=None)
    def scores(panel, endpoint, year, encoded):
        sample = data[panel, endpoint]
        chosen, info = engine.search(sample, year, json.loads(encoded))
        held = [r for r in sample if r.year == year]
        return tuple(engine.squared(chosen(r)-r.label) for r in held), info["selected"]

    def predict(task, year, spec):
        return scores(*task[:2], year, json.dumps(spec, sort_keys=True))
    return predict


def rows_and_effects(histories, receipts, data, *, series=runner.SERIES):
    predict = score_function(data)
    records, payments, trajectories, vectors = {}, {}, [], {}
    checks = {}
    for task in series:
        founder, _ = predict(task, fb.HOLDOUT, engine.FOUNDER)
        sample = [r for r in data[task[:2]] if r.year == fb.HOLDOUT]
        for arm in fb.ARMS:
            prev = founder
            for gen, h in enumerate(histories[task, arm], 1):
                name = h["slot"]
                path = "shared" if gen == 1 else arm
                candidate = h["parent"] if h["decision"] == "failed" else h["proposed"]
                parent, _ = predict(task, fb.HOLDOUT, h["parent"])
                check(prev == parent, "Discontinuous trajectory")
                proposed, winning = predict(task, fb.HOLDOUT, candidate)
                active, selected = predict(task, fb.HOLDOUT, h["active"])
                check(active == (proposed if h["decision"] == "accept" else parent), "Wrong active policy")
                gain = difference(founder, active)
                raw = difference(parent, proposed)
                change = difference(parent, active)
                vectors[task, arm, gen] = (sample, gain, raw, change)
                effects = engine.estimate(sample, gain)
                common = dict(task="-".join(task[:2]), draw=task[2], generation=gen)
                trajectories.append(dict(**common, arm=arm, slot=name, selected=selected,
                                         founder_loss=stats.fmean(founder), loss=stats.fmean(active),
                                         gain=effects["gain"], se=effects["se"], adjacent=stats.fmean(change),
                                         proposal_gain=stats.fmean(raw)))
                prev = active
                if name in records:
                    check(gen == 1, "Unexpected reused proposal")
                    continue
                year = h["audit"]["year"] + 1
                next_old, _ = predict(task, year, h["parent"])
                next_new, _ = predict(task, year, candidate)
                delta = difference(next_old, next_new)
                checks[name] = ([r for r in data[task[:2]] if r.year == year], delta)
                next_gain = stats.fmean(delta)
                old = "rollback" if h["previous_rule"] == "reverse" else h["previous_rule"]
                records[name] = dict(slot=name, **common, arm=path, decision=h["decision"],
                                     reason=h["reason"], previous_rule=old, provisional=h["provisional"],
                                     gate_gain=h["gate"]["gain"], gate_se=h["gate"]["se"],
                                     audit_gain=h["audit"]["gain"], audit_se=h["audit"]["se"],
                                     gate_z=h["rule"]["gate_z"], audit_z=h["rule"]["audit_z"],
                                     misses=h["rule"].get("misses"), prior_positive=h["rule"].get("positive_gates"),
                                     min_audit_gain=h["audit"]["worst_drop"],
                                     gate_choice=h["gate"]["selected"], audit_choice=h["audit"]["selected"],
                                     final_choice=winning, next_year=year, next_gain=next_gain,
                                     proposal_gain=stats.fmean(raw), active_gain=effects["gain"])
                receipt = receipts[name]
                fields = ("requested", "effort", "version", "actual_model", "seconds", "exit", "error",
                          "input_tokens", "output_tokens", "total_tokens", "cached_input_tokens",
                          "reasoning_output_tokens", "cost_usd", "reconnections", "https_retry")
                payments[name] = dict(slot=name, **common, arm=path, status=h["decision"],
                                      **{k: receipt.get(k) for k in fields})
    return list(records.values()), list(payments.values()), trajectories, vectors, checks


def eligible(task, section):
    return section in ("all", "-".join(task[:2]), "draw-" + str(task[2]))


def contrast(vectors, section, gen, component, arm=None, subtract=None, *, series=runner.SERIES):
    def observation(task, g):
        if arm:
            return vectors[task, arm, g][component]
        return difference(vectors[task, "visible", g][component], vectors[task, "masked", g][component])
    samples = []
    for task in series:
        if eligible(task, section):
            values = observation(task, gen)
            if subtract:
                values = difference(values, observation(task, subtract))
            samples.append((vectors[task, "visible", gen][0], values))
    return combine(samples)


def effects(vectors, *, series=runner.SERIES):
    for section in SECTIONS:
        if not any(eligible(t, section) for t in series):
            continue
        for generation, baseline in [(1, None), (2, None), (3, None), (4, None), (4, 2), (4, 1)]:
            row = {"section": section, "checkpoint": str(generation) if not baseline else f"4-{baseline}"}
            for label, component in (("active", 1), ("proposal", 2), ("adjacent", 3)):
                for key, arm in (("visible", "visible"), ("masked", "masked"), ("difference", None)):
                    x = contrast(vectors, section, generation, component, arm, baseline, series=series)
                    row.update(n=x["n"], journals=x["journals"])
                    row[label+"_"+key] = x["gain"]
                    row[label+"_"+key+"_se"] = x["se"]
            yield row


def audit_policy(decisions):
    """Condition on actual proposals. Do not claim to reconstruct alternative policy paths."""
    for name in ("adaptive", "previous_rule", "always", "never"):
        def action(d):
            if d["decision"] == "failed":
                return "failed"
            if name == "adaptive":
                return d["decision"]
            if name == "previous_rule":
                return d[name]
            return "accept" if name == "always" else "reject"
        for which in ("all", "accept", "reject", "rollback", "failed"):
            group = [d for d in decisions if action(d) == which or which == "all" and action(d) != "failed"]
            if not group:
                continue
            gains = [d["next_gain"] for d in group]
            kept = [g if action(d) == "accept" else 0.0 for d, g in zip(group, gains, strict=True)]
            regret = [max(0, x) - y for x, y in zip(gains, kept, strict=True)]
            yield dict(policy=name, action=which, count=len(group),
                       beneficial=sum(x > fb.FLOOR for x in gains), harmful=sum(x < -fb.FLOOR for x in gains),
                       neutral=sum(abs(x) <= fb.FLOOR for x in gains),
                       mean_proposed_gain=stats.fmean(gains), mean_realized_gain=stats.fmean(kept),
                       mean_regret=stats.fmean(regret))


def policy_contrasts(decisions, checks):
    """One weight per valid slot. Repeated articles remain in the same journal cluster."""
    for policy in ("previous_rule", "always", "never"):
        articles, changes = [], []
        changed = 0
        for row in decisions:
            if row["decision"] == "failed":
                continue
            default = row["previous_rule"] == "accept" if policy == "previous_rule" else policy == "always"
            sign = int(row["decision"] == "accept") - int(default)
            changed += abs(sign)
            held, values = checks[row["slot"]]
            check(len(held) == len(values) == 300, "Unbalanced follow-up sample")
            articles.extend(held)
            changes.extend(sign * x for x in values)
        if articles:
            result = engine.estimate(articles, changes)
            yield dict(comparator=policy, valid_slots=len(changes)//300, switches=changed,
                       unique_articles=len(set(r.id for r in articles)), journals=result["journals"],
                       adaptive_gain=result["gain"], se=result["se"])


def budget(rows, *, pairs=8):
    out = {}
    for key in ("shared", "visible", "masked", "all"):
        items = [r for r in rows if key == "all" or r["arm"] == key]
        out[key] = dict(calls=len(items), failures=sum(r["status"] == "failed" for r in items),
                        missing_tokens=sum(r["total_tokens"] is None for r in items),
                        unknown_cost=sum(r["cost_usd"] is None for r in items),
                        **{f: sum(r[f] for r in items if r[f] is not None)
                           if any(r[f] is not None for r in items) else None for f in ("input_tokens", "output_tokens",
                            "total_tokens", "reasoning_output_tokens", "reconnections")})
    check([out[k]["calls"] for k in ("shared", "visible", "masked", "all")] == [pairs, pairs*3, pairs*3, pairs*7],
          "Unequal request counts")
    return out


def as_csv(rows):
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue()


def score(base):
    histories, receipts = runner.run(base)
    data = {(p, e): fb.load(base, p, e, locked=True) for p in fb.PANELS for e in fb.ENDPOINTS}
    choices, costs, trajectories, vectors, checks = rows_and_effects(histories, receipts, data)
    policies = list(audit_policy(choices))
    estimate = list(effects(vectors))
    usage = budget(costs)
    out = {"decisions.csv": as_csv(choices), "usage.csv": as_csv(costs),
           "paths.csv": as_csv(trajectories), "contrasts.csv": as_csv(estimate),
           "actions.csv": as_csv(policies), "action_contrasts.csv": as_csv(list(policy_contrasts(choices, checks))),
           "accounting.json": json.dumps(usage, indent=2, sort_keys=True)+"\n"}
    return out, estimate, policies


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true", help="Write new results without replacing any files")
    p.add_argument("--directory", type=Path, default=runner.BASE)
    args = p.parse_args()
    outputs, estimate, policies = score(args.directory)
    for name, content in outputs.items():
        path = args.directory / name
        if args.write:
            with path.open("x", encoding="utf8", newline="\n") as f:
                f.write(content)
        else:
            check(path.read_text(encoding="utf8") == content, "Mismatch in " + name)
    for r in estimate:
        if r["section"] == "all" or r["checkpoint"] == "4":
            print(r["section"], r["checkpoint"], *(f"{r[k]:+.8f}" for k in
                  ("active_visible", "active_masked", "active_difference", "active_difference_se",
                   "proposal_difference", "adjacent_difference")))
    print(as_csv(policies))


if __name__ == "__main__":
    main()
