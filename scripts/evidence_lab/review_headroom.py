"""Descriptive bounds and search regret. Never used in calibration or selection."""
from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
import argparse

from scripts.evidence_lab import evaluate_review_inheritance as experiment

study, run = experiment.study, experiment.run
BASE = run.BASE


def ceiling(cases):
    """Best retrospective lookup by signal pair on one supplier half."""
    buckets = defaultdict(lambda: [0, 0])
    for (x, y, z), n in cases.items():
        if x > 0:
            buckets[x, y][0] += max(0, z)*n
            buckets[x, y][1] += max(0, -z)*n
    return dict(keys=len(buckets), ambiguous=sum(min(v) > 0 for v in buckets.values()),
                floor=sum(min(v) for v in buckets.values()),
                continue_cost=sum(v[1] for v in buckets.values()),
                withdraw_cost=sum(v[0] for v in buckets.values()))


def disagreements(samples, fits):
    comparisons = {"inherit_reset": ("inherit", "reset"), "state_reset": ("inherit_state", "reset_state"),
                   "feedback": ("inherit", "inherit_state"), "direction": ("common_inherit", "common_reset")}
    counts = {}
    for name, pair in comparisons.items():
        series = []
        for g in study.G:
            total = Counter()
            affected = material = 0
            for c in study.CHAINS:
                row = Counter()
                for j, block in enumerate(samples):
                    actions = [[study.decision(fits[1-j], c, (arm, g), x, y) for x, y, _ in block]
                               for arm in pair]
                    row.update(study.changes(block, *actions))
                total.update(row)
                affected += row["changed"] > 0
                material += row["nonzero"] > 0
            series.append(dict(total, affected_paths=affected, material_paths=material))
        counts[name] = series
    return counts


def diagnostic(rows, bank, fits, histories, result):
    samples = [Counter(), Counter()]
    for row in rows:
        for review in row["reviews"]:
            for block, cases in zip(samples, study.transfer.ordered(review, *bank), strict=True):
                block.update(cases)
    info = [ceiling(block) for block in samples]
    denominator = sum(b.total() for b in samples)*200
    floor = sum(item["floor"] for item in info)/denominator
    fixed = sum(result["components"]["continue"][0]["loss_pp"][k]
                for k in ("reject_trial", "reject_final", "trial_harm"))
    room = {}
    for m in study.METHODS:
        room[m] = [v-fixed-floor for v in result["means"][m]]
        run.check(min(room[m]) > -1e-12, "Below retrospective floor")
    run.check(abs(room["continue"][5]+floor-sum(b["continue_cost"] for b in info)/denominator) < 1e-12,
              "Forced continuation mismatch")
    trajectories = {}
    for arm in study.policy.ARMS:
        for common in (False, True):
            label = ("common_" if common else "")+arm
            series = []
            for g in study.G:
                totals = Counter()
                for c in study.CHAINS:
                    p = histories[f"{c}-{arm}"][g-1]["retained"] if g else study.policy.INITIAL
                    for j, cases in enumerate(samples):
                        fit = fits[1-j]["fits"][f"{c}-{label}"][g]
                        values = [study.policy.cost(study.policy.rule(p, s, common=common), cases)
                                  for s in study.policy.STEPS]
                        selected = values[study.policy.STEPS.index(fit["step"])]
                        totals.update(dict(start=values[0], attainable=min(values), actual=selected,
                                           calibration_regret=selected-min(values),
                                           realized_gain=values[0]-selected))
                point = {k: v/(6*denominator) for k, v in totals.items()}
                run.check(abs(point["actual"]+fixed-result["means"][label][g]) < 1e-12, "Selection mismatch")
                series.append(point)
            trajectories[label] = series
    return dict(admitted_by_fold=info, fixed_pp=fixed, terminal_floor_pp=floor,
                remaining_pp=room, selection_pp=trajectories, disagreement=disagreements(samples, fits))


def replay(create=False):
    receipt = run.read(BASE/"evaluation.json")
    for k, value in receipt["outputs"].items():
        run.check(run.digest(BASE/k) == value, "Changed evaluation")
    run.check(receipt["inputs"] == experiment.inputs(), "Changed pipeline")
    bank = study.offers(run.read(run.prior.BASE/"decisions.json")["histories"])
    panel, fits = run.read(BASE/"panel.json"), run.read(BASE/"fits.json")
    histories = run.read(BASE/"decisions.json")["histories"]
    results = run.read(BASE/"results.json")
    data = {k: diagnostic(panel[k]["rows"], bank, fits, histories, results[k]) for k in results}
    value = dict(code=run.digest(Path(__file__)), receipt=run.digest(BASE/"evaluation.json"), panels=data)
    run.verify(BASE/"headroom.json", experiment.canonical(value), create=create)
    print("Verified descriptive ceilings", run.digest(BASE/"headroom.json"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--create", action="store_true")
    replay(parser.parse_args().create)
