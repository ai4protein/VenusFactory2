"""Independent verification of the trial-learning interval calculations.

Reads only the two loss tables and reported statistics in results.json. Run
check_trial_learning separately to establish that the underlying losses agree
with the rule histories and numerical panel. Arithmetic consistency alone does
not establish coverage of the intervals or independence of the observations.
"""
from __future__ import annotations

import argparse
from fractions import Fraction
from hashlib import sha256
from itertools import combinations
import json
from math import isfinite, pi, sin, sqrt, tan
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
STUDY = "docs/rsi/trial-learning"
ARMS = ("record", "shuffled", "state", "empirical", "zero", "keep", "trial_all")
N_PATHS = 6
N_TESTS = 8
ALPHA = Fraction(1, 20)


def require(valid, message):
    if not valid:
        raise ValueError(message)


def critical_t():
    """Invert the Student t(5) upper tail at alpha / (2 * 8).

    Substitute t = sqrt(5) cot(theta) in the density. The integral from
    zero to theta of 8 sin(u)^4 / (3 pi) is the survival probability.
    """
    target = float(ALPHA/(2*N_TESTS))
    lo, hi = 0., pi/2
    for _ in range(64):
        theta = (lo+hi)/2
        tail = (theta-2*sin(2*theta)/3+sin(4*theta)/12)/pi
        if tail < target:
            lo = theta
        else:
            hi = theta
    return sqrt(5)/tan((lo+hi)/2)


def mean(values):
    return sum(values, Fraction())/len(values)


def margin(values):
    """Exact variance of a marginal mean and all single-unit deletions."""
    n = len(values)
    require(n >= 2, "At least two marginal observations required")
    center = mean(values)
    variance = sum((v-center)**2 for v in values)/(n*(n-1))
    deleted = [(n*center-v)/(n-1) for v in values]
    return variance, [float(min(deleted)), float(max(deleted))]


def estimate(matrix, critical):
    # Work with the actual binary values of the archived cells. In particular
    # do not apply a tolerance to the win/loss counts or to coincident effects.
    rows = [[Fraction(x) for x in line] for line in matrix]
    by_path = [mean(line) for line in rows]
    by_group = [mean(line) for line in zip(*rows, strict=True)]
    point = mean(by_path)
    require(point == mean(by_group), "Different weighting across axes")
    v_path, leave_path = margin(by_path)
    v_group, leave_group = margin(by_group)
    se = sqrt(v_path+v_group)
    delta = critical*se
    flat = [x for line in rows for x in line]
    return dict(pp=float(point), se=se, adjusted=[float(point)-delta, float(point)+delta],
                chain_se=sqrt(v_path), topic_se=sqrt(v_group),
                by_chain=list(map(float, by_path)), by_topic=list(map(float, by_group)),
                leave_chain=leave_path, leave_topic=leave_group,
                paired=dict(wins=sum(v > 0 for v in flat), losses=sum(v < 0 for v in flat), ties=flat.count(0)))


def trajectory(paths):
    per_path = [[mean(rounds) for rounds in path] for path in paths]
    levels = [mean(column) for column in zip(*per_path, strict=True)]
    gains = [a-b for a, b in zip(levels[:-1], levels[1:], strict=True)]
    early, late = sum(gains[1:3]), sum(gains[3:])
    return dict(trajectory=list(map(float, levels)), by_chain=[list(map(float, row)) for row in per_path],
                adjacent_gain_pp=list(map(float, gains)), g0_to_g5_pp=float(sum(gains)),
                g1_to_g5_pp=float(early+late), early_gain_pp=float(early), late_gain_pp=float(late),
                acceleration_pp=float(late-early))


def tensors(primary, direct):
    """Convert [chain-arm][generation][topic] arrays to exact, aligned values."""
    keys = {f"{i}-{arm}" for i in range(1, N_PATHS+1) for arm in ARMS}
    count, outputs = None, []
    for table in (primary, direct):
        require(type(table) is dict and set(table) == keys, "Incomplete path coverage")
        data = {}
        for arm in ARMS:
            paths = []
            for c in range(1, N_PATHS+1):
                sequence = table[f"{c}-{arm}"]
                require(type(sequence) is list and len(sequence) == 6, "Expected G0 through G5")
                path = []
                for line in sequence:
                    require(type(line) is list and len(line) >= 2, "Expected multiple groups")
                    if count is None:
                        count = len(line)
                    require(len(line) == count and all(type(x) in (int, float) and isfinite(x)
                            and 0 <= x <= 100 for x in line), "Unaligned group count or invalid loss")
                    path.append(list(map(Fraction, line)))
                if arm in ("state", "shuffled"):
                    require(path[:2] == data["record"][c-1][:2], "Unpaired G0 or G1")
                paths.append(path)
            data[arm] = paths
        outputs.append(data)
    return count, *outputs


def calculate(primary, direct):
    count, p, d = tensors(primary, direct)
    arms = {a: dict(primary=trajectory(p[a]), direct=trajectory(d[a])) for a in ARMS}
    paired = {}
    for i in range(N_PATHS):
        rows = {}
        for j in range(count):
            history = {a: [row[j] for row in p[a][i]] for a in ARMS}
            last = history["record"][5]
            effects = {"end_"+a: history[a][5]-last for a in ("shuffled", "state", "empirical", "zero")}
            effects["end_g1"] = history["record"][1]-last
            for other in ("state", "shuffled"):
                gap = [history[other][g]-history["record"][g] for g in (1, 3, 5)]
                effects["accel_"+other] = (gap[2]-gap[1])-(gap[1]-gap[0])
            effects["direct_zero"] = d["zero"][i][5][j]-d["record"][i][5][j]
            for name, value in effects.items():
                rows.setdefault(name, []).append(float(value))
        for name, row in rows.items():
            paired.setdefault(name, []).append(row)
    critical = critical_t()
    require(len(paired) == N_TESTS, "Incomplete family of contrasts")
    return dict(panel=dict(chains=N_PATHS, topics=count, familywise_alpha=float(ALPHA), critical_t=critical,
                           df=N_PATHS-1, comparisons=N_TESTS),
                arms=arms, contrasts={k: estimate(values, critical) for k, values in paired.items()},
                coincident_contrasts=[[a, b] for a, b in combinations(paired, 2) if paired[a] == paired[b]])


def compare(wanted, observed, label):
    if type(wanted) is dict:
        require(type(observed) is dict and wanted.keys() == observed.keys(), label+" keys")
        return max(compare(v, observed[k], label+"."+k) for k, v in wanted.items())
    if type(wanted) is list:
        require(type(observed) is list and len(wanted) == len(observed), label+" shape")
        return max((compare(v, observed[i], f"{label}[{i}]") for i, v in enumerate(wanted)), default=0.)
    if type(wanted) is float:
        require(type(observed) in (int, float) and isfinite(observed)
                and abs(observed-wanted) <= 1e-10, label+" differs")
        return abs(observed-wanted)
    require(type(wanted) is type(observed) and wanted == observed, label+" differs")
    return 0.


def distinct(pairs):
    value = dict(pairs)
    require(len(pairs) == len(value), "Duplicate JSON key")
    return value


def invalid(value):
    raise ValueError("Nonfinite JSON constant")


def verify(root=ROOT):
    path = Path(root).resolve()/STUDY/"results.json"
    require(path.is_file() and not path.is_symlink() and path.resolve() == path.absolute(),
            "Missing or indirect results file")
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    data = json.loads(raw, object_pairs_hook=distinct, parse_constant=invalid)
    result = calculate(data["primary"], data["direct"])
    reported = {k: v for k, v in data["statistics"].items() if k != "warning"}
    discrepancy = compare(result, reported, "statistics")
    keys = ("pp", "adjusted", "se", "chain_se", "topic_se", "leave_chain", "leave_topic")
    contrasts = {k: {field: v[field] for field in keys} for k, v in result["contrasts"].items()}
    stages = ("early_gain_pp", "late_gain_pp", "acceleration_pp")
    effects = {arm: {kind: {k: row[k] for k in stages} for kind, row in outputs.items()}
               for arm, outputs in result["arms"].items()}
    return dict(results_sha256=sha256(raw).hexdigest(), max_abs_error=discrepancy, panel=result["panel"],
                verified_intervals=len(contrasts), contrasts=contrasts, effects=effects,
                coincident_contrasts=result["coincident_contrasts"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="Repository or offline archive root")
    print(json.dumps(verify(parser.parse_args().root), sort_keys=True, indent=2))
