"""Descriptive decompositions for a fixed set of external ranking opportunities."""
from collections import Counter
from math import fsum

from scripts.evidence_lab import direct_transfer as tr

C = range(1, 7)
G = range(6)
ERRORS = ("missed", "harmful", "withdrawn_good")


def error(judge, x, y, z):
    outcome = tr.policy.verdict(judge, x, y)
    if z == 0:
        return "tie"
    if outcome == "reject" and z > 0:
        return "missed"
    if outcome == "accept" and z < 0:
        return "harmful"
    if outcome == "rollback" and z > 0:
        return "withdrawn_good"
    return "other"


def changes(sample, judges):
    if len(judges) != 6:
        raise ValueError("Missing checkpoints")
    series = [Counter({k: 0 for k in (*ERRORS, "other", "tie", "a_zero")}) for _ in G]
    transitions = [Counter() for _ in G]
    for (_, a, b, c), n in sample.items():
        status = [error(judge, a, b, c) for judge in judges]
        for g in G:
            series[g][status[g]] += n
            series[g]["a_zero"] += n*(a == 0)
            if g:
                transitions[g][status[g-1]+"_to_"+status[g]] += n
        transitions[0][status[1]+"_to_"+status[5]] += n
    return dict(counts=[dict(row) for row in series], g1_to_g5=dict(transitions[0]),
                adjacent=[dict(row) for row in transitions[1:]])


def sensitivities(year, rows, prior, fits, histories, original):
    """Shift both ends of a pair, retaining assignment and all other inputs."""
    samples = [Counter() for _ in range(16)]
    for row in rows:
        for a, b, x, y, z in tr.pairs.paired(year, row):
            for j, cells in enumerate(samples):
                cells[prior[(a+j)%16][(b+j)%16], x, y, z] += 1
    size = 144*len(rows)
    if not size or any(sample.total() != size for sample in samples):
        raise ValueError("Unbalanced rotation")
    zero = Counter()
    for (_, x, y, z), n in samples[0].items():
        zero[0, x, y, z] += n
    cache, paths = {}, {}

    def measure(rule, sample, key):
        token = tuple(rule), key
        if token not in cache:
            cache[token] = tr.policy.loss(rule, sample)/(200*size)
        return cache[token]

    for c in C:
        key = f"{c}-learn"
        programs = [tr.policy.INITIAL]+[e["retained"] for e in histories[key]]
        checkpoints = []
        for g, program in enumerate(programs):
            rule = fits["checkpoints"][key][g]["rule"]
            common = fits["checkpoints"][f"{c}-common_learn"][g]["rule"]
            losses = [measure(rule, sample, j) for j, sample in enumerate(samples)]
            selected = losses[0]
            start = measure(program["seed"], samples[0], 0)
            common_selected = measure(common, samples[0], 0)
            neutral = measure(tr.policy.START, samples[0], 0)
            for arm, actual in (("learn", selected), ("common_learn", common_selected)):
                expected = original["losses"][arm][str(c)][g]
                if abs(actual-fsum(expected)/len(expected)) > 1e-12:
                    raise ValueError("Primary measurement changed")
            checkpoints.append(dict(actual=selected, start=start, fitting_gain=start-selected,
                                    zero=measure(rule, zero, -1), rotations=losses[1:],
                                    rotated=fsum(losses[1:])/15, common=common_selected,
                                    neutral=neutral, common_fitting_gain=neutral-common_selected))
        paths[str(c)] = checkpoints
    means = {name: [fsum(path[g][name] for path in paths.values())/6 for g in G]
             for name in paths["1"][0] if name != "rotations"}
    return dict(paths=paths, means=means)


def analyse(year, rows, plan, fits, histories, original):
    groups = [tr.pairs.episodes(year, r, plan) for r in rows]
    _, banks = tr._donors(fits, groups)
    if not banks[1]:
        raise ValueError("No complete triple")
    errors = {}
    for c in C:
        combined = Counter()
        for sample in banks[c]:
            combined.update(sample)
        judges = [f["judge"] for f in fits["checkpoints"][f"{c}-learn"]]
        errors[str(c)] = changes(combined, judges)
    totals = {}
    for field, length in (("counts", 6), ("adjacent", 5)):
        totals[field] = []
        for k in range(length):
            bucket = Counter()
            for v in errors.values():
                bucket.update(v[field][k])
            totals[field].append(dict(bucket))
    net = Counter()
    for v in errors.values():
        net.update(v["g1_to_g5"])
    totals["g1_to_g5"] = dict(net)
    extra = sensitivities(year, rows, plan["prior"], fits, histories, original)
    return dict(supervisor=totals, paths=errors, prior=extra)
