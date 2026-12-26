"""Measure realized, forgone and harmful upgrades along the recorded paths."""
from __future__ import annotations

from collections import Counter
import argparse

from . import run_attribution as study

p = study.policy


def compare(before, after, trials):
    parent = [p.act(before, x, y) for x, y, z in trials]
    proposed = [p.act(after, x, y) for x, y, z in trials]
    # For identical opportunities the change in return equals the negative change in regret.
    changes = [int(b == "accept") - int(a == "accept") for a, b in zip(parent, proposed, strict=True)]
    values = [int(d)*z for d, (_, _, z) in zip(changes, trials, strict=True)]
    return dict(gain_bp=sum(values), opportunities=len(values),
                action_changes=sum(a != b for a, b in zip(parent, proposed, strict=True)),
                choice_changes=sum(d != 0 for d in changes), cost_changes=sum(v != 0 for v in values),
                wins=sum(v > 0 for v in values), losses=sum(v < 0 for v in values))


def decision(row, trials):
    action = row["action"]
    if action == "failed":
        return dict(action=action, error=row["error"], outcome="no_proposal")
    delta = compare(row["before"], row["proposal"], trials)
    gain = delta["gain_bp"]
    if not delta["action_changes"]:
        status = "same_actions"
    elif not delta["choice_changes"]:
        status = "same_choices"
    elif not delta["cost_changes"]:
        status = "same_losses"
    elif not gain:
        status = "offsetting"
    else:
        status = _classify(action, gain)
    return dict(delta, action=action, outcome=status, signals=row["signals"])


def _classify(action, gain):
    if action == "accept":
        return "beneficial_accept" if gain > 0 else "false_accept"
    return ("correct_" if gain < 0 else "false_") + action


def summary(decisions, n):
    eligible = [r for r in decisions if "gain_bp" in r]
    # Every slot enters the denominator, including failures, which made no change.
    scale = len(decisions)*n*100
    adopted = sum(r["gain_bp"] for r in eligible if r["action"] == "accept")
    missed = sum(max(0, r["gain_bp"]) for r in eligible if r["action"] != "accept")
    harms = sum(max(0, -r["gain_bp"]) for r in eligible if r["action"] == "accept")
    potential = sum(max(0, r["gain_bp"]) for r in eligible)
    if potential - missed - harms != adopted:
        raise ValueError("Broken gain decomposition")
    return dict(slots=len(decisions), valid=len(eligible),
                actions=dict(Counter(r["action"] for r in decisions)),
                outcomes=dict(Counter(r["outcome"] for r in decisions)),
                proposed_pp=sum(r["gain_bp"] for r in eligible)/scale, admitted_pp=adopted/scale,
                potential_pp=potential/scale, missed_pp=missed/scale, harm_pp=harms/scale)


def analyse(paths, triples, scores):
    trials = [t for group in triples for t in group]
    signs = [set((z > 0)-(z < 0) for x, y, z in group) for group in triples]
    positive, negative = [sum(k in s for s in signs) for k in (1, -1)]
    out = dict(positive_clusters=positive, negative_clusters=negative,
               both_clusters=sum({-1, 1} <= s for s in signs),
               discrimination_support=min(positive, negative) >= 10, arms={})
    for arm in study.ALL:
        stages = []
        for g in range(4):
            rows = [decision(paths[c, arm][g], trials) for c in study.CHAINS]
            totals = summary(rows, len(trials))
            expected = scores["arms"][arm][g+1]["adjacent_gain_pp"]
            if totals["admitted_pp"] != expected:
                raise ValueError("Admissions do not reproduce observed gains")
            stages.append(dict(totals, by_chain=rows))
        out["arms"][arm] = dict(stages=stages,
                               post_shared=summary([r for s in stages[1:] for r in s["by_chain"]], len(trials)))
    # Document when the true and sham rules make different final choices on the same panel.
    out["paired"] = {}
    for other in ("sham", "state", "empirical"):
        rows = [compare(paths[c, other][-1]["after"], paths[c, "truth"][-1]["after"], trials)
                for c in study.CHAINS]
        out["paired"][other] = {k: sum(r[k] for r in rows) for k in rows[0]}
        total = out["paired"][other]
        if total["gain_bp"] / (100*total["opportunities"]) != scores["contrasts"][other]["pp"]:
            raise ValueError("Inconsistent comparison")
    return out


def development_memory(paths, blocks):
    """Compare retrospective errors with the errors of the incumbent at the time.

    This diagnostic concerns the linked arm. Neither set includes outcomes
    after the start of the generation receiving the prompt.
    """
    output = []
    for generation in (2, 3, 4):
        recent, at_time = Counter(), Counter()
        count = changed = changed_choice = 0
        for chain in study.CHAINS:
            path = paths[chain, "truth"]
            current = path[generation-1]["before"]
            for index, block in enumerate(blocks[chain][:2*(generation-1)]):
                previous = path[index//2]["before"]
                for triple in block:
                    for x, y, z in triple:
                        a, b = p.act(previous, x, y), p.act(current, x, y)
                        changed += int(a != b)
                        changed_choice += int((a == "accept") != (b == "accept"))
                        at_time[a] += p.loss(a, z)
                        recent[b] += p.loss(b, z)
                        count += 1
        output.append(dict(generation=generation, total=count, changed_action=changed,
                           changed_choice=changed_choice,
                           original_regret_pp=sum(at_time.values()) / (100*count),
                           replayed_regret_pp=sum(recent.values()) / (100*count)))
    return output


def run(base=study.BASE, *, write=False):
    study.require_same(base/"locked.json", study.fingerprint(base), create=False)
    rows = study.read(base/"cohort.json")["rows"]
    families, _, later, _ = study.split(rows)
    groups = study.groups(later, "test")[0]
    triples = study.trials(families, groups, study.pairs(True))
    histories = study.read(base/"decisions.json")["histories"]
    paths = {(c, a): histories[f"{c}-{a}"] for c in study.CHAINS for a in study.ALL}
    result = analyse(paths, triples, study.read(base/"results.json"))
    result["replayed_memory"] = development_memory(paths, study.development(rows)[1])
    study.require_same(base/"upgrades.json", result, create=write)
    print("Verified upgrades against all recorded parents")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    run(write=parser.parse_args().write)
