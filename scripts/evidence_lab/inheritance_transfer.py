"""Cross-calibrate inherited generators on adjacent pairs of review groups.

Each direction uses one calibration group and one untouched test group. The
two directions contribute a single paired observation. A common bank of 78
historical substitutions is fixed independently of the learning paths.
"""
from __future__ import annotations

from collections import Counter
from itertools import permutations

from scripts.evidence_lab import run_trial_learning as run, trial_transfer as transfer


policy = run.policy
ARMS = ("active", "frozen", "state", "empirical", "zero")
CHAINS = range(1, 7)
DIRECT = 6 * 3 * 90
PRIMARY = 6 * 78 * 6
ENDPOINTS = ("primary", "direct", "adaptation", "unadapted")


def _generator(program):
    """Canonical key for a validated trial generator."""
    if (not isinstance(program, dict) or set(program) != {"seed", "axis", "window"}
            or type(program["window"]) is not int or not 1 <= program["window"] <= 4
            or not isinstance(program["axis"], list) or len(program["axis"]) != 11
            or any(type(x) is not int or abs(x) > (100 if i == 1 else 10000)
                   for i, x in enumerate(program["axis"])) or not any(program["axis"])):
        raise ValueError("Invalid inherited generator")
    return transfer._rule(program["seed"]), tuple(program["axis"]), program["window"]


def _compile(histories):
    """Store a calibration target, seed and historical rule at each checkpoint."""
    expected = {f"{c}-{arm}" for c in CHAINS for arm in ARMS[:-1]}
    if not isinstance(histories, dict) or set(histories) != expected:
        raise ValueError("Expected six chains of four historical arms")
    start = transfer._rule(policy.START)
    programs, rules, checkpoints = {}, {start: policy.START}, {}
    for c in CHAINS:
        for arm in ARMS:
            label = f"{c}-{arm}"
            path = histories.get(label, [dict(retained=None, after=policy.START)]*5)
            if not isinstance(path, (list, tuple)) or len(path) != 5:
                raise ValueError("Expected G1 through G5")
            target = "empirical" if arm == "empirical" else None
            checkpoints[label, 0] = target, start, start
            for g, event in enumerate(path, 1):
                if (not isinstance(event, dict) or "after" not in event
                        or (arm != "empirical" and "retained" not in event)):
                    raise ValueError("Incomplete inherited state")
                after = transfer._rule(event["after"])
                rules[after] = event["after"]
                retained = event.get("retained")
                seed = start
                if arm == "empirical":
                    if retained is not None:
                        raise ValueError("Empirical path cannot retain a generator")
                elif retained is None:
                    target = None
                else:
                    target = _generator(retained)
                    programs[target] = retained
                    seed = target[0]
                    rules[seed] = retained["seed"]
                checkpoints[label, g] = target, seed, after
    return programs, rules, checkpoints


def _training(reviews):
    histogram = Counter()
    for review in reviews:
        for i in (0, 3, 6):
            pools = review[i:i+3]
            for j in range(1, 16):
                histogram.update(permutations(p[j]-p[0] for p in pools))
    if histogram.total() != DIRECT:
        raise ValueError("Incomplete calibration group")
    return histogram


def _direction(calibration, test, programs, rules, checkpoints, sources):
    # Even a four-round generator receives exactly one calibration group.
    past = [_training(calibration)]
    fitted = {None: policy.START, "empirical": policy.empirical(past)}
    for key, program in programs.items():
        fitted[key] = policy.propose(program, past)[0]
    selected = {k: transfer._rule(rule) for k, rule in fitted.items()}
    judges = {selected[k]: rule for k, rule in fitted.items()}

    # Freeze selection before evaluating any test scores. A donor's chain
    # number has no correspondence with the new judge's chain number.
    direct, offers = transfer._opportunities(test, {**rules, **judges}, sources)
    samples = Counter()
    for changes in offers.values():
        samples.update(changes)
    if samples.total() != PRIMARY:
        raise ValueError("Expected all 78 donor slots in each review and assignment")
    primary = {}
    for key, rule in judges.items():
        costs = transfer._audit(rule, samples)
        primary[key] = sum(costs[name+"_bp"] for name in transfer.ERRORS)
    result = {}
    for slot, (target, seed, after) in checkpoints.items():
        key = selected[target]
        result[slot] = (primary[key], direct[key], direct[seed]-direct[key], direct[after])
    return result


def analyse(histories, donors, rows):
    """Return chain-by-generation paired losses and adaptation gains in pp.

    Primary and direct are calibrated test losses. Adaptation is uncalibrated
    seed loss minus calibrated direct loss on the very same test group.
    Unadapted is the historical retained rule's direct loss. The empirical
    comparator refits at every checkpoint including G0, using START as seed.
    """
    transfer._validate(rows)
    if len(rows)//2 < 30:
        raise ValueError("Expected at least 30 complete pairs")
    programs, rules, checkpoints = _compile(histories)
    donor_rules, _, sources = transfer._paths(donors)
    rules.update(donor_rules)
    output = {endpoint: {f"{c}-{arm}": [[] for _ in range(6)]
                         for c in CHAINS for arm in ARMS} for endpoint in ENDPOINTS}
    for i in range(0, len(rows)-1, 2):
        a, b = rows[i]["reviews"], rows[i+1]["reviews"]
        ab = _direction(a, b, programs, rules, checkpoints, sources)
        ba = _direction(b, a, programs, rules, checkpoints, sources)
        for name, g in checkpoints:
            # Each direction has equal weight. Two periods per observation
            # and 100 basis points per percentage point give a factor of 400.
            for endpoint, x, y in zip(ENDPOINTS, ab[name, g], ba[name, g], strict=True):
                count = PRIMARY if endpoint == "primary" else DIRECT
                output[endpoint][name][g].append((x+y)/(400*count))
    return output
