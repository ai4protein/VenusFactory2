"""Descriptive paired-feedback sensitivity with fixed delivered histories.

The primary assignment is repeat 0. No draw changes selection, adaptation
features, action membership, support, or the set of assessment groups.
"""
from collections import Counter, defaultdict
from hashlib import sha256
from statistics import median

from scripts.evidence_lab import check_feedback_operator as check


METHODS = ("shuffled", *check.BRANCHES)
REPEATS = range(32)
G = range(6)


def _reassign(values, path, branch, repeat):
    """Place only the consequences in hash order, keeping row order fixed."""
    prefix = ("vf-operator-permute-v1" if repeat == 0 else f"vf-operator-repeat-v1|{repeat}")
    seed = f"{prefix}|{path}|{branch}|".encode("ascii")
    order = sorted(range(len(values)), key=lambda i: sha256(seed+str(i).encode("ascii")).digest())
    return [values[i] for i in order]


def _compile(spec, training, targets):
    """Compile supported cells once. Support and backoff do not depend on benefits.

    A training case may contribute to both a fine cell and a pooled fallback
    cell. A test case always uses only its first supported cell.
    """
    if spec is None:
        return ()
    cells = defaultdict(list)
    for i, (features, _) in enumerate(training):
        key = check._key(spec, features)
        cells[key].append(i)
        while spec[5] and key:
            key = key[:-1]
            cells[key].append(i)
    selected = defaultdict(Counter)
    for features, changes in targets.items():
        key = check._key(spec, features)
        while len(cells.get(key, ())) < spec[3] and spec[5] and key:
            key = key[:-1]
        if len(cells.get(key, ())) >= spec[3]:
            selected[key].update(changes)
    return tuple((cells[key], len(cells[key])*spec[4], changes.total(), changes)
                 for key, changes in selected.items())


def _earn(cells, values, size=None):
    """For additional repeats only the joint sum matters. No new group scoring."""
    if size is None:
        return sum(total for ids, threshold, total, _ in cells
                   if total and sum(map(values.__getitem__, ids)) > threshold)
    group_values = [0]*size
    for ids, threshold, _, amounts in cells:
        if sum(map(values.__getitem__, ids)) > threshold:
            for i, gain in amounts.items():
                group_values[i] += gain
    return group_values


def _verify(losses, path, g, empty, paired, permuted):
    observed = {}
    for name in ("aligned", *METHODS):
        if (name not in losses or set(losses[name]) != set(check.PATHS)
                or len(losses[name][path]) != 6 or len(losses[name][path][g]) != len(empty)):
            raise ValueError("Incomplete primary permutation comparison")
        observed[name] = losses[name][path][g]
    for i, base in enumerate(empty):
        correct = base-sum(paired[k][i] for k in check.BRANCHES)
        expected = {k: correct+paired[k][i]-permuted[k][i] for k in check.BRANCHES}
        expected["shuffled"] = base-sum(permuted[k][i] for k in check.BRANCHES)
        expected["aligned"] = correct
        for name, amount in expected.items():
            actual = observed[name][i]
            if type(actual) not in (int, float) or actual != amount/(80*200):
                raise ValueError(f"Primary mismatch {name} path {path} G{g} group {i+1}")
    return len(empty)*len(observed)


def _series(sums, denominator):
    return dict(curve_pp=[v/denominator for v in sums],
                g5_minus_g1_pp=(sums[5]-sums[1])/denominator,
                g5_minus_g3_pp=(sums[5]-sums[3])/denominator)


def _stats(values):
    return dict(median_pp=median(values), range_pp=[min(values), max(values)],
                positive=sum(v > 0 for v in values), negative=sum(v < 0 for v in values),
                ties=values.count(0))


def _summarize(draws):
    return {k: dict(curve_pp=[_stats([draw[k]["curve_pp"][g] for draw in draws]) for g in G],
                    g5_minus_g1_pp=_stats([draw[k]["g5_minus_g1_pp"] for draw in draws]),
                    g5_minus_g3_pp=_stats([draw[k]["g5_minus_g3_pp"] for draw in draws]))
            for k in METHODS}


def analyse(histories, adaptation, groups, losses):
    """Compute and verify the primary assignment and 31 fixed additional assignments.

    All effects are means over the same paths and document groups in percentage
    points. Positive values indicate lower loss with correctly paired benefits.
    """
    check._validate(adaptation, 4000)
    if not isinstance(groups, (list, tuple)) or len(groups) < 200:
        raise ValueError("At least 200 held-out groups required")
    versions, ledger = check._histories(histories)
    context = check._context(adaptation)
    rewards = {k: [v for _, v in rows] for k, rows in context.items()}
    fixed, targets, _ = check._project(groups)
    size = len(groups)
    compiled, aligned = {}, {}
    sums = [{k: [0]*6 for k in check.BRANCHES} for _ in REPEATS]
    verified = 0
    for path in check.PATHS:
        retained, _ = versions[path]
        signatures = []
        for program in retained:
            ids = {}
            for k, spec in program.items():
                key = k, tuple(spec) if spec is not None else None
                if key not in compiled:
                    compiled[key] = _compile(spec, context[k], targets[k])
                    vector = _earn(compiled[key], rewards[k], size)
                    aligned[key] = vector, sum(vector)
                ids[k] = key
            signatures.append(ids)
        for repeat in REPEATS:
            shuffled = {k: _reassign(rewards[k], path, k, repeat) for k in check.BRANCHES}
            cache = {}
            for g, ids in enumerate(signatures):
                for k, key in ids.items():
                    if key not in cache:
                        if repeat:
                            cache[key] = None, _earn(compiled[key], shuffled[k])
                        else:
                            vector = _earn(compiled[key], shuffled[k], size)
                            cache[key] = vector, sum(vector)
                    sums[repeat][k][g] += aligned[key][1]-cache[key][1]
                if repeat == 0:
                    verified += _verify(losses, path, g, fixed["empty"],
                                        {k: aligned[key][0] for k, key in ids.items()},
                                        {k: cache[key][0] for k, key in ids.items()})
    denominator = len(check.PATHS)*size*80*200
    draws = []
    for repeat, amounts in enumerate(sums):
        amounts["shuffled"] = [sum(amounts[k][g] for k in check.BRANCHES) for g in G]
        draws.append(dict(repeat=repeat, **{k: _series(amounts[k], denominator) for k in METHODS}))
    return dict(draws=draws, summary=_summarize(draws), additional=_summarize(draws[1:]),
                groups=size, paths=len(check.PATHS), repeats=len(draws), verified_losses=verified,
                failures=ledger["failures"], failure_types=ledger["failure_types"],
                scope="Descriptive sensitivity only. Repeat 0 reproduces the primary assignment. "
                      "Summary uses all 32 assignments, additional uses repeats 1 through 31. "
                      "Positive values favor aligned feedback. Each path and action keeps a common "
                      "permutation across generations. Repeats share observations and retained "
                      "learners, are not independent samples and do not change primary decisions.")
