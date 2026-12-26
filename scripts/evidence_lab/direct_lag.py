"""Post-seal diagnostics for the lag between a selection error and a new decision."""
from __future__ import annotations

import argparse
import json
from collections import Counter
from math import isclose
from scripts.evidence_lab import run_direct_review as run


def lag(path, rows):
    """Follow the first possible update, without attributing its cause."""
    if len(path) != 5 or len(rows) != len(path):
        raise ValueError("Incomplete trajectory")
    history = []
    for i, (event, row) in enumerate(zip(path, rows, strict=True)):
        if row["generation"] != i+1 or row["action"] != event["action"]:
            raise ValueError("Misaligned decision")
        error = row["selection_error"]
        if not error:
            continue
        case = dict(generation=i+1, error=error, status="terminal")
        history.append(case)
        if i == 4:
            continue
        offer = path[i+1]
        if offer["proposed"] is None:
            case.update(status="delivery_failed")
            continue
        old, new = offer["before"]["judge"], offer["proposed"]["judge"]
        case.update(old=old, new=new, update=offer["action"])
        if old == new:
            case.update(status="unchanged")
            continue
        if offer["action"] != "accept":
            case.update(status="not_installed")
            continue
        if offer["retained"]["judge"] != new:
            raise ValueError("Selected judge was not retained")
        if i == 3:
            case.update(status="installed_at_end")
            continue
        following = path[i+2]
        if following["before"]["judge"] != new:
            raise ValueError("Next decision used a different judge")
        if following["action"] == "failed":
            case.update(status="next_failed")
            continue
        a, b, c = following["gains"]
        observed, alternate = (run.policy.verdict(j, a, b) for j in (new, old))
        if following["action"] != observed:
            raise ValueError("Unexpected decision")
        value = dict(reject=0, rollback=b, accept=b+c)
        case.update(status="disagreement" if observed != alternate else "agreement",
                    acting_generation=i+3, gains=[a,b,c], observed=observed,
                    alternate=alternate, saving_pp=(value[observed]-value[alternate])/200)
    return history


def delivery(ledger, slots):
    calls = [ledger["usage"][s] for s in slots]
    tokens = {k: dict(known=sum(r[k] for r in calls if r[k] is not None),
                      missing=sum(r[k] is None for r in calls)) for k in
              ("input_tokens", "output_tokens", "total_tokens", "cached_input_tokens",
               "reasoning_output_tokens", "reconnections", "https_retry")}
    return dict(n=len(calls), tokens=tokens, status=dict(Counter(r["error"] or "ok" for r in calls)),
                unknown_model=sum(r["actual_model"] is None for r in calls),
                unknown_cost=sum(r["cost_usd"] is None for r in calls))


def analyse(ledger, development):
    paths = ledger["histories"]
    cases = {k: lag(v, development["decisions"][k]) for k,v in paths.items() if k.endswith("-learn")}
    stats = Counter(item["status"] for items in cases.values() for item in items)
    exposure = {a: delivery(ledger, [e["slot"] for k, events in paths.items() if k.endswith("-"+a)
                                     for e in events]) for a in run.policy.ARMS}
    aligned = {}
    for c in run.CHAINS:
        aligned[str(c)] = [[a for a in run.policy.ARMS if paths[f"{c}-{a}"][g]["error"]]
                           for g in range(5)]
    return dict(cases=cases, counts=dict(stats), exposure=exposure,
                unique=delivery(ledger, list(ledger["usage"])), failed_arms=aligned)


def assess():
    from scripts.evidence_lab import direct_sensitivity
    base = run.BASE
    def fetch(name):
        return run.read(base/(name+".json"))
    for lock in ("evaluation", "frozen"):
        for stem, expected in fetch(lock).items():
            run.check(run.digest(base/(stem+".json")) == expected, "Mismatched "+stem)
    result = analyse(fetch("decisions"), fetch("development"))
    fits, raw, summary, extra = map(fetch, ("fits","results","summary","mechanisms"))
    plan = fetch("dispatch")["groups"]
    result["external"] = {}
    for year, cohort in fetch("panel").items():
        groups = [run.direct_pairs.episodes(int(year), row, plan) for row in cohort["rows"]]
        stats = direct_sensitivity.analyse(fits, groups, raw[year])
        means = summary["years"][year]["supervisor"]["means"]
        curves = []
        for g, row in enumerate(raw[year]["components"]["supervisor"]["learn"]):
            n = row["opportunities"] - extra[year]["supervisor"]["counts"][g]["a_zero"]
            trials = row["tried"] - row["tried_x_zero"]
            if not 0 <= trials <= n:
                raise ValueError("Invalid trial count")
            curves.append(dict(g=g, offers=n, trials=trials, fraction=trials/n if n else None,
                               vs_none=means["none"][g]-means["learn"][g]))
        for name, effect in stats["full"]["mean_gain_pp"].items():
            expected = summary["years"][year]["supervisor"]["contrasts"][name]["pp"]
            if not isclose(effect, expected, abs_tol=1e-12):
                raise ValueError("Supervisory effect mismatch")
        result["external"][year] = dict(sensitivity=stats, nonzero=curves)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="save new descriptive diagnostics once")
    args = parser.parse_args()
    out = run.BASE/"sensitivity.json"
    if args.write and out.exists():
        raise ValueError("Already recorded")
    value = assess()
    run.verify(out, json.loads(json.dumps(value, allow_nan=False)), create=args.write)
    print("Direct review sensitivity", run.digest(out), value["counts"])
