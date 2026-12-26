"""Supplemental controls. Run only after the primary records are sealed."""
from __future__ import annotations

import argparse
from collections import Counter
from fractions import Fraction
from math import sqrt
from statistics import mean

from . import run_attribution as run, attribute_upgrades, score_attribution
from .check_attribution import score as rescore


def correspondence(blocks, manipulated):
    """Centered delayed gains, preserving the paired ordering within each triple."""
    dot = ss = other = equal = count = 0
    for real, fake in zip(blocks, manipulated, strict=True):
        for t, u in zip(real, fake, strict=True):
            if (sorted(z for x, y, z in t) != sorted(z for x, y, z in u)
                    or [r[:2] for r in t] != [r[:2] for r in u]):
                raise ValueError("Inconsistent control")
            total = sum(z for x, y, z in t)
            for a, b in zip(t, u, strict=True):
                x, y = len(t)*a[2] - total, len(t)*b[2] - total
                dot += x*y
                ss += x*x
                other += y*y
                equal += int(x == y)
                count += 1
    return dict(n=count, identical=equal, centered_correlation=dot/sqrt(ss*other) if ss*other else None)


def later_only(original, replacement):
    """The sensitivity is paired. No families, references or years may change."""
    families, _, late, _ = run.split(original)
    wanted = {r["topic"]: (name, r["gold"], r["year"]) for name in late for r in families[name]}
    got, early, included, mixed = run.split(replacement)
    if early or mixed or included != late or wanted != {
        r["topic"]: (r["family"], r["gold"], r["year"]) for r in replacement
    }:
        raise ValueError("Changed evaluation sample")
    return got


def coverage(families, groups, methods, paths):
    """Recovery on the third family of each triple, without rounding a change to basis points."""
    by_topic = []
    choices = []
    pairs = run.pairs(True)
    for first, second, last in groups:
        by_topic.append([mean(Fraction(r["hits"][i], r["gold"]) for r in families[last])
                         for i in range(len(methods))])
        choices.append(run.trials(families, [[first, second, last]], pairs)[0])
    fixed = {m: float(100*mean(col)) for m, col in zip(methods, zip(*by_topic, strict=True), strict=True)}
    # How much reference recovery was actually at stake, irrespective of regret?
    def metric(label):
        total = Fraction()
        count = 0
        for group, lookup in zip(choices, by_topic, strict=True):
            for (x, y, _), (i, j) in zip(group, pairs, strict=True):
                for chain in run.CHAINS:
                    if label in {"keep", "accept", "oracle"}:
                        adopt = label == "accept" or (label == "oracle" and lookup[j] > lookup[i])
                    else:
                        policy = run.policy.INITIAL if label == "initial" else paths[chain, label][-1]["after"]
                        adopt = run.policy.act(policy, x, y) == "accept"
                    total += lookup[j if adopt else i]
                    count += 1
        return float(100*total/count)
    return dict(families=len(groups), fixed_percent=fixed, decisions_percent={
        k: metric(k) for k in ("keep", "accept", "initial", *run.ALL, "oracle")
    })


def accounting(usage):
    out = {}
    for arm in ("shared", *run.ARMS, "all"):
        calls = sum(usage.values(), []) if arm == "all" else usage[arm]
        totals = {k: sum(r[k] for r in calls if r.get(k) is not None)
                  for k in ("input_tokens", "cached_input_tokens", "output_tokens",
                            "reasoning_output_tokens", "total_tokens")}
        missing = {k: sum(r.get(k) is None for r in calls) for k in totals}
        out[arm] = dict(calls=len(calls), versions=dict(Counter(r["version"] or "unknown" for r in calls)),
                        known=totals, missing=missing, transport_errors=sum(bool(r["error"]) for r in calls),
                        reconnect_notices=sum(r.get("reconnections") or 0 for r in calls),
                        https_fallbacks=sum(bool(r.get("https_retry")) for r in calls))
    return out


def execute(base=run.BASE, *, write=False):
    run.require_same(base/"locked.json", run.fingerprint(base), create=False)
    primary, purged = [run.read(base/name) for name in ("cohort.json", "purged.json")]
    methods = primary["meta"]["methods"]
    rows = primary["rows"]
    design, blocks, manipulated = run.development(rows)
    # The last two blocks cannot enter a later prompt in a four-generation study.
    control = {str(c): correspondence(blocks[c][:6], manipulated[c][:6]) for c in run.CHAINS}
    archive = run.read(base/"decisions.json")
    history = archive["histories"]
    paths = {(c, a): history[f"{c}-{a}"] for c in run.CHAINS for a in run.ALL}
    families = run.split(rows)[0]
    filtered = later_only(rows, purged["rows"])
    groups = design["later"]
    test = run.trials(filtered, groups, run.pairs(True))
    results = score_attribution.score(paths, test)
    other = rescore(history, test)
    for key in ("arms", "controls", "panel"):
        if results[key] != other[key]:
            raise ValueError("Independent score disagrees on "+key)
    for key in results["contrasts"]:
        if abs(results["contrasts"][key]["pp"]-other["contrasts"][key]["pp"]) > 1e-12:
            raise ValueError("Independent contrast disagrees")
    analysis = dict(control=control, usage=accounting(archive["usage"]),
                    recovery=coverage(families, groups, methods, paths),
                    purged_recovery=coverage(filtered, groups, methods, paths),
                    purged_results=results, purged_upgrades=attribute_upgrades.analyse(paths, test, results))
    run.require_same(base/"sensitivity.json", analysis, create=write)
    print("Checked the control, physical slots, article overlap and recovery")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    execute(write=parser.parse_args().write)
