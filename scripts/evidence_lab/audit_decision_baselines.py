"""Post hoc fixed decision rules on the sealed bibliographic experiments.

Only the independent standard-library replay is imported. A comparator makes a
one-step choice on the original proposal, with no change to future histories.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
import math
from pathlib import Path

if __package__:
    from . import check_challenge as ch
else:
    import check_challenge as ch

d, tr, check = ch.d, ch.tr, ch.check
RULES = ("keep", "replace", "both_positive")


def scaled(x):
    return round(x * 1_000_000, 6)


def choose(rule, r):
    """Use only evidence available at admission. An exact tie fails either test."""
    if rule == "keep":
        return False
    if rule == "replace":
        return True
    check(rule == "both_positive", "Unknown baseline")
    return min(r["gate_gain"], r["audit_gain"]) > d.TOL


def compare(rows, vectors):
    """Regret includes ties. Accuracy excludes ties. Positive contrasts favour the observed rule."""
    valid = [r for r in rows if r["decision"] != "failed"]
    n = len(valid)
    check(n > 0, "No valid decisions")
    nonzero = sum(abs(r["feedback_gain"]) > d.TOL for r in valid)
    stats = dict(opportunities=len(rows), valid=n, distinct_slots=len({r["slot"] for r in valid}),
                 non_ties=nonzero)
    for rule in ("observed", *RULES):
        accepts = [r["decision"] == "accept" if rule == "observed" else choose(rule, r) for r in valid]
        losses = [max(0, (-1 if a else 1) * r["feedback_gain"]) for r, a in zip(valid, accepts)]
        regret = math.fsum(losses) / n
        correct = sum(abs(r["feedback_gain"]) > d.TOL and (r["feedback_gain"] > 0) == a
                      for r, a in zip(valid, accepts))
        out = dict(accept=sum(accepts), correct=correct, regret=scaled(regret))
        if rule == "observed":
            original = regret
        else:
            items = [dict(r, benchmark="accept" if a else "reject") for r, a in zip(valid, accepts)]
            size, journals, gain, se = tr.paired(items, vectors, "benchmark")
            check(abs(regret - original - gain) <= d.TOL, "Paired effects disagree with mean regret")
            stats.update(articles=size, journals=journals)
            out.update(observed_advantage=scaled(gain), se=scaled(se))
        stats[rule] = out
    return stats


def subsets(rows, vectors):
    """Omit whole tasks. Keep other choices and training histories fixed."""
    report = {"all": compare(rows, vectors)}
    for name in sorted({r["task"] for r in rows}):
        report["omit_" + name] = compare([r for r in rows if r["task"] != name], vectors)
    return report


def primary(calls, main, data):
    """Recover the original parent and delayed per-article loss differences for both paths."""
    scores = d.Replay(data)
    arms = {arm: [] for arm in d.ARMS}
    vectors = {}
    for name, r in main.items():
        panel, endpoint, _, generation, arm = name.split("-")
        year = d.YEARS[int(generation)-1][2]
        parent = d.loads(calls[name]["prompt"].split("\nEvidence:\n", 1)[1])["active"]
        candidate = parent if r["decision"] == "failed" else d.prior.decode(calls[name])[0]
        losses = [scores.fit(panel, endpoint, year, json.dumps(p, sort_keys=True)).losses
                  for p in (parent, candidate)]
        vectors[name] = {x["id"]: (x["journal"], losses[0][x["id"]] - losses[1][x["id"]])
                         for x in data[panel] if x["year"] == year}
        for key in d.ARMS if arm == "shared" else (arm,):
            arms[key].append(dict(r, task=panel + "-" + endpoint, slot=name))
    return {arm: subsets(rows, vectors) for arm, rows in arms.items()}


def overlap(first, second):
    """Count exact journal field matches, with no attempt to reconcile aliases."""
    previous = [r for sample in first.values() for r in sample]
    target = [r for sample in second.values() for r in sample if r["year"] == 2025]
    names = {r["journal"] for r in target}
    result = dict(articles=len(target), journals=len(names))
    for label, years in (("all", previous), ("through_2024", [r for r in previous if r["year"] < 2025]),
                         ("only_2025", [r for r in previous if r["year"] == 2025])):
        shared = names & {r["journal"] for r in years}
        result[label] = dict(journals=len(shared), articles=sum(r["journal"] in shared for r in target))
    return result


def transition(records, vectors):
    """Check the empirical G2 to G3 switch pattern article by article."""
    def actions(g):
        return {(r["slot"], r["learner"]): r for r in records if r["generation"] == g}

    before, after = actions(2), actions(3)
    check(before.keys() == after.keys() and len(before) == 144, "Missing paired decisions")
    items = [dict(r, earlier=before[k]["decision"]) for k, r in after.items()]
    changed = [r for r in items if tr.indicator(r, "earlier")]
    effects = Counter()
    switches = []
    for r in changed:
        multiplier = tr.indicator(r, "earlier")
        switches.append([*r["slot"], r["learner"], multiplier])
        for uid, (_, value) in vectors[r["slot"]].items():
            effects[uid] += multiplier * value
    one = vectors["F", "cited", 1, 0]
    alias = vectors["F", "cited", 3, 1]
    check(one.keys() == alias.keys() == effects.keys() and all(v == 0 for _, v in alias.values()),
          "Expected identical held-out losses for programs 3 and 1")
    check(all(effects[k] == 2 * v for k, (_, v) in one.items()), "Switch identity failed")
    contrasts = {}
    for task in [None, *sorted({r["task"] for r in items})]:
        keep = [r for r in items if r["task"] != task]
        _, _, reduction, se = tr.paired(keep, vectors, "earlier")
        contrasts["all" if task is None else "omit_" + task] = dict(
            n=len(keep), reduction=scaled(reduction), se=scaled(se))
    return dict(switches=sorted(switches), affected_articles=len(effects),
                exact_sum="2 * (F-cited loss 1 - F-cited loss 0)", comparisons=contrasts)


def audit(base=d.BASE):
    base = Path(base)
    calls, source, transfer, probes, challenge = ch.archives(base)
    _, _, transferred, _ = tr.archives(base)
    a = d.panels(source)
    ids = {r["id"] for sample in a.values() for r in sample}
    b = tr.articles(transfer, ids)
    ids.update(r["id"] for sample in b.values() for r in sample)
    c = ch.articles(challenge, ids)
    main, _, _ = d.replay(calls, a)
    d.check_table(base / "decisions.csv", main)
    states = tr.checkpoints(main)
    external, external_vectors, _ = tr.replay(transferred, b, states)
    extra, extra_vectors, _, _ = ch.replay(probes, c, states)
    tr.compare_csv(base / "transfer/decisions.csv", external, ("slot", "learner", "generation"))
    tr.compare_csv(base / "challenge/decisions.csv", [{k: v for k, v in r.items() if k != "slot"}
                                                    for r in extra], ch.KEYS)
    report = dict(units="millionths of Brier loss", design="post hoc, one-step fixed histories",
                  journal_overlap={"primary_to_transfer": overlap(a, b), "primary_to_challenge": overlap(a, c),
                                   "transfer_to_challenge": overlap(b, c)},
                  live=primary(calls, main, a), challenge_G2_to_G3=transition(extra, extra_vectors))
    for label, rows, vectors, size in (("transfer", external, external_vectors, 36),
                                       ("challenge", extra, extra_vectors, 144)):
        report[label] = {}
        for g in range(5):
            checkpoint = [r for r in rows if r["generation"] == g]
            check(len(checkpoint) == size, "Wrong checkpoint size")
            report[label]["G" + str(g)] = subsets(checkpoint, vectors)
    return report


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--directory", type=Path, default=d.BASE)
    cli.add_argument("--write", action="store_true", help="Create a new audit without overwriting an existing file")
    args = cli.parse_args()
    result = audit(args.directory)
    path = args.directory / "baseline_audit.json"
    if args.write:
        with path.open("x", encoding="utf8", newline="\n") as f:
            json.dump(result, f, indent=2, allow_nan=False)
            f.write("\n")
    else:
        check(d.loads(path.read_bytes()) == result, "Baseline audit differs")
    print("Verified", path)
