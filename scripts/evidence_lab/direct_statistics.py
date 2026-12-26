"""Planned contrasts for paired citation decisions and cross-path supervision."""
from __future__ import annotations

from math import fsum, isfinite

from scripts.evidence_lab.score_trial_learning import _estimate


CRITICAL = 6.13836972712
PATHS = tuple(map(str, range(1, 7)))
G = range(6)
RANKING = {"g1": ("learn", 1), "late": ("learn", 3),
           "reset": ("reset", 5), "fixed": ("fixed", 5), "state": ("state", 5),
           "prior4": ("prior4", 5), "calibrated": ("calibrated", 5), "nonstrict": ("nonstrict", 5),
           "common_g1": ("common_learn", 1), "common_reset": ("common_reset", 5)}
SUPERVISOR = {"g0": ("learn", 0), "g1": ("learn", 1), "reset": ("reset", 5),
              "state": ("state", 5), "all": ("all", 5)}


def describe(losses, comparisons, size):
    means = {}
    for name, series in losses.items():
        if (size < 2 or set(series) != set(PATHS) or any(len(path) != 6 for path in series.values())
                or any(len(row) != size or any(type(x) not in (int, float) or not isfinite(x) or not 0 <= x <= 100
                                               for x in row) for path in series.values() for row in path)):
            raise ValueError("Expected a complete path-by-checkpoint-by-group tensor")
        means[name] = [fsum(x for c in PATHS for x in series[c][g])/(6*size) for g in G]
    for c in PATHS:
        if any(losses["learn"][c][0] != losses[k][c][0] for k in ("reset", "fixed", "state")):
            raise ValueError("Initial losses disagree")
        if any(losses["learn"][c][1] != losses[k][c][1] for k in ("reset", "state")):
            raise ValueError("Shared initialization differs")
    estimates = {}
    for name, (arm, checkpoint) in comparisons.items():
        treatment = "common_learn" if name.startswith("common_") else "learn"
        gains = [[a-b for a, b in zip(losses[arm][c][checkpoint], losses[treatment][c][5], strict=True)]
                 for c in PATHS]
        row = _estimate(gains)
        point, width = row["pp"], row["se"]*CRITICAL
        row["adjusted"] = [point-width, point+width]
        estimates[name] = row
    curve = means["learn"]
    return dict(means=means, contrasts=estimates,
                adjacent=[curve[g-1]-curve[g] for g in range(1, 6)])


def evaluate(dataset):
    support = dataset["support"]
    if support["groups"] != 3*support["triples"]+support["remainder"] or support["remainder"] not in range(3):
        raise ValueError("Unbalanced triples")
    ranking = describe(dataset["losses"], RANKING, support["groups"])
    supervisor = describe(dataset["supervisor"], SUPERVISOR, support["triples"])
    for key in ("positive", "negative", "supervisor_positive", "supervisor_negative"):
        n = support[key]
        if type(n) is not int or not 0 <= n <= support["triples" if key.startswith("supervisor_") else "groups"]:
            raise ValueError("Invalid support")
    valid = (support["groups"] >= 60 and min(support[k] for k in
             ("positive", "negative", "supervisor_positive", "supervisor_negative")) >= 10)
    targets = [v for k, v in ranking["contrasts"].items() if k != "late"]
    targets.extend(supervisor["contrasts"].values())
    useful = valid and all(v["adjusted"][0] > .01 for v in targets)
    sustained = (useful and ranking["contrasts"]["late"]["adjusted"][0] > 0
                 and min(ranking["adjacent"][1:]+supervisor["adjacent"][1:]) >= 0)
    return dict(ranking=ranking, supervisor=supervisor,
                criteria=dict(support=valid, useful=useful, sustained=sustained))


def joint(data):
    if set(data) != {"2023", "2022"}:
        raise ValueError("Both years are required")
    return {name: all(row["criteria"][name] for row in data.values())
            for name in ("support", "useful", "sustained")}
