"""Crossed precision planning on historical development records only.

The reference, pooled and conditional rules are fixed analytical controls.
None are model submissions. No new outcome data or previous tests are read.
"""
from hashlib import sha256
import itertools
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "opportunity-pilot"))
import opportunities as o

SEAL = "0e9ff4f18da7895f67ad2c32e12c35c397954f3974e30af9fa9eb975f580d401"
COLUMNS = ("pooled U", "conditional U", "conditional D")
UNIT = 400_000
DRAWS = 30_000


def digest(*terms):
    return sha256("|".join(map(str, terms)).encode()).digest()


def journal_gain(delta, counts):
    """Accumulate both predictors before exact nearest-even integer rounding."""
    sizes = np.asarray(counts, dtype=np.int64)
    if (delta.dtype != np.int64 or delta.shape != (2, int(sizes.sum())) or
            sizes.ndim != 1 or not sizes.size or np.any(sizes <= 0)):
        raise ValueError("Require two predictors and a full journal partition")
    # A period contains two bounded halves. This also bounds the sum on the
    # largest journal, including differencing, both periods and both predictors.
    limit = 80*o.e.s.SCALE
    if (np.any(delta < -limit) or np.any(delta > limit)
            or int(sizes.max()) > np.iinfo(np.int64).max // (2*limit)):
        raise ValueError("Unsafe integer accumulation")
    subtotal = np.add.reduceat(delta.sum(axis=0), np.cumsum([0, *sizes[:-1]]))
    denominator = 8*sizes
    q, r = np.divmod(subtotal, denominator)
    rounded = q + ((2*r > denominator) | ((2*r == denominator) & (q%2 == 1)))
    return rounded, 2*r == denominator


def archival():
    seal = o.read("sealed.json", SEAL)
    registration = o.read("registration.json", seal["registration.json"])
    history = o.read("ledger.json", seal["ledger.json"])["history"]
    data = o.read("development.json", registration["sources"]["docs/rsi/venue-editor/development.json"])
    seed = registration["seed"]
    cohorts, order = o.layout(seed)
    rounds, receipt = o.offers(history, cohorts)
    offers = sum(rounds, [])
    sources = sum(cohorts, [])
    if len(offers) != 235 or len(receipt["excluded"]["failed"]) != 9 or len(set(sources)) != 12:
        raise ValueError("Unexpected offer inventory")
    src = np.stack([o.e.source_rows(data, k) for k in o.e.PARENTS])

    # Round only after averaging the paired integer difference, as in the pilot.
    programs = {o.wire(x): x for _, _, a, b in offers for x in (a, b)}
    returns = {key: o.e.s.apply(x, src)[3] for key, x in programs.items()}
    values, differences = [], []
    ties = 0
    for name, _, a, b in offers:
        delta = returns[o.wire(b)] - returns[o.wire(a)]
        exact, tie = journal_gain(delta, data["blocks"])
        ties += int(tie.sum())
        first = np.rint(o.e.journals(delta / 4., data["blocks"]).mean(axis=0))
        for i in np.flatnonzero(first != exact):
            if not tie[i] or abs(int(first[i])-int(exact[i])) != 1:
                raise ValueError("Unexplained numerical disagreement")
            differences.append([name, int(i), int(first[i]), int(exact[i])])
        values.append(exact[order].reshape(60, 6))
    matrix = np.stack(values, axis=1)
    blocks, identities = {}, {}
    for name, start in (("feedback", 0), ("one", 4), ("two", 8)):
        chosen = sources[start:start+4]
        ids = [[i for i, row in enumerate(offers) if row[1] == p] for p in chosen]
        if not all(ids):
            raise ValueError("Empty source path")
        keys = sum(ids, [])
        parents = {o.wire(offers[i][2]) for i in keys}
        children = {o.wire(offers[i][3]) for i in keys}
        identities[name] = parents | children
        blocks[name] = (chosen, ids)
    reuse = {a+"_"+b: len(identities[a] & identities[b])
             for a, b in itertools.combinations(identities, 2)}
    return seed, matrix, [row[0] for row in offers], blocks, dict(
        half_ties=ties, changes_from_first_run=differences,
        joint_program_counts=reuse, sources={k: v[0] for k, v in blocks.items()},
        valid_per_source={k: list(map(len, v[1])) for k, v in blocks.items()},
        earlier_offers=receipt, values_sha256=sha256(matrix.astype("<i8").tobytes()).hexdigest())


def cells(pair):
    total = pair[..., 0] + pair[..., 1]
    return 2*(total > 0) + (np.abs(total) > np.abs(pair[..., 0] - pair[..., 1]))


def reference(a, b):
    return np.where(a <= 0, 0, np.where(a+b > 0, 2, 1))


def reassign(rows, slot_names, position, seed):
    """One group from one source. Keep entire terminal pairs together."""
    action = reference(rows[:, :2].sum(-1), rows[:, 2:4].sum(-1))
    mappings = [np.arange(len(rows))]
    for index in range(1, 17):
        ids = np.empty(len(rows), dtype=int)
        for k in range(3):
            ordered = sorted(np.flatnonzero(action == k),
                             key=lambda i: digest(seed, "reset-precision-v1", position,
                                                  index, slot_names[i]))
            ids[ordered] = ordered[1:]+ordered[:1]
        mappings.append(ids)
    return rows[np.stack(mappings), 4:6]


def fit_terms(rows, terminal):
    """Count evidence once per source. Addition refits either fixed rule."""
    a = rows[:, :2].sum(-1)
    b = rows[:, 2:4].sum(-1)
    c = terminal.sum(-1)
    ia = cells(rows[:, :2])
    ib = 4*ia + cells(rows[:, 2:4])
    x = np.zeros((len(c), 22), dtype=np.int64)
    for k in range(4):
        choose = ia == k
        x[:, k] = (b + c*(a+b > 0))[:, choose].sum(-1)
    for k in range(16):
        x[:, 4+k] = c[:, ib == k].sum(-1)
    x[:, 20] = (b+c).sum(-1)
    x[:, 21] = c.sum(-1)
    return x


def fit(matrix, ids, slot_names, groups, seed):
    changes = total = 0
    by_path = []
    for indexes in ids:
        path = []
        for g in groups:
            early = matrix[g, indexes]
            terminal = reassign(early, [slot_names[i] for i in indexes], g+1, seed)
            sums = terminal.sum(-1)
            changes += int((sums[1:] != sums[0]).sum())
            total += int(sums[1:].size)
            path.append(fit_terms(early[:, :4], terminal))
        by_path.append(np.stack(path))
    return np.stack(by_path), dict(changed=changes, possible=total)


def choose(fitted, early, pooled):
    """A determines admission. Only the continuation decision can use B."""
    if early.shape[-1] != 4:
        raise ValueError("New decisions receive A1, A2, B1 and B2 only")
    a = early[..., :2].sum(-1)
    if fitted is None:
        return reference(a, early[..., 2:].sum(-1))
    if pooled:
        bias = fitted[..., 20, None, None]
    else:
        bias = fitted[..., cells(early[..., :2])]
    enter = 16*a + bias > 0
    b = early[..., 2:4].sum(-1)
    if pooled:
        bias = fitted[..., 21, None, None]
    else:
        bias = fitted[..., 4 + 4*cells(early[..., :2]) + cells(early[..., 2:4])]
    keep = 4*(a+b) + bias > 0
    return np.where(enter, np.where(keep, 2, 1), 0)


def utility(action, b, c):
    return b*(action > 0) + c*(action == 2)


def errors(action, c):
    return np.where(action == 2, np.maximum(-c, 0), np.maximum(c, 0))

def score(rows, weights, detailed):
    a, b, c = [rows[..., i:i+2].sum(-1) for i in (0, 2, 4)]
    ref = reference(a, b)
    base = utility(ref, b, c)
    ref_errors = errors(ref, c)
    report = {"reference": float((np.maximum.reduce([np.zeros_like(b), b, b+c])-base).mean()/UNIT)}
    tensor = []
    for pooled, name in ((True, "pooled"), (False, "conditional")):
        estimates = weights[:1] if pooled else weights
        if pooled and not np.all(weights[..., 20:] == weights[:1, ..., 20:]):
            raise ValueError("Pooled feedback changed in permutation")
        votes = choose(estimates, rows[..., :4], pooled)
        increments = (utility(votes, b, c)-base).mean(axis=-1)/UNIT
        u = increments[0]
        perm = u if pooled else increments[1:].mean(axis=0)
        tensor.append(u)
        if not pooled:
            tensor.append(u-perm)
        if detailed:
            zero = choose(None, rows[..., :4], pooled)
            if not np.all(zero == ref):
                raise ValueError("Missing feedback should reproduce the reference")
            diff = ref_errors-errors(votes[0], c)
            report[name] = dict(U=float(u.mean()), P=float(perm.mean()), Z=0.,
                                D=float((u-perm).mean()))
            for typ, sign in (("corrected", 1), ("introduced", -1)):
                report[name][typ] = {k:float((np.maximum(sign*diff, 0)*(ref == j)).mean()/UNIT)
                                     for j, k in enumerate("RWA")}
    return np.stack(tensor), report


def evaluate(test, training, repeat, detailed=False):
    # Permutations x feedback groups x terms. A repetition duplicates all
    # evidence for that source, including its prespecified permutations.
    if not np.any(repeat):
        raise ValueError("No training sources")
    terms = np.einsum("p,pflt->lft", repeat, training, optimize=False)
    predictions, paths = [], []
    for rows in test:
        estimates, path = score(rows, terms, detailed)
        predictions.append(estimates)
        paths.append(path)
    return np.stack(predictions, axis=-1), paths


def combine(paths):
    def reduce_tree(items):
        if isinstance(items[0], dict):
            return {k:reduce_tree([s[k] for s in items]) for k in items[0]}
        return float(np.mean(items))
    return reduce_tree(paths)


def summarize(arm, test, fit_data, seed, draws):
    base = np.ones(len(fit_data), dtype=np.int64)
    values, paths = evaluate(test, fit_data, base, detailed=True)
    checked = combine(paths)
    point = values.mean(axis=(1, 2, 3))
    threshold = max(.10, .05*checked["reference"])
    drops = {}
    # Recompute all fitted biases if an entire feedback path is omitted.
    refits = []
    for k in range(len(base)):
        weights = base.copy()
        weights[k] = 0
        new, _ = evaluate(test, fit_data, weights)
        refits.append(new.mean(axis=(1, 2, 3)))
    drops["feedback_source"] = np.stack(refits, axis=1)
    for dim, name in enumerate(("feedback_group", "scoring_group", "scoring_source"), 1):
        axis = tuple(i for i in range(1, 4) if i != dim)
        means = values.mean(axis=axis)
        drops[name] = (means.sum(axis=1, keepdims=True)-means)/(values.shape[dim]-1)
    seed_int = int.from_bytes(digest(seed, "reset-precision-v1", "bootstrap", arm), "big")
    rng = np.random.Generator(np.random.PCG64(seed_int))
    sizes = [len(base), *values.shape[1:]]
    counts = [rng.multinomial(n, np.full(n, 1/n), size=draws) for n in sizes]
    unique, selectors = np.unique(counts[0], axis=0, return_inverse=True)
    selectors = selectors.ravel()
    distribution = np.empty((draws, len(point)))
    for k, repeat in enumerate(unique):
        ids = np.flatnonzero(selectors == k)
        batch, _ = evaluate(test, fit_data, repeat)
        tmp = np.einsum("bf,kfgs->bkgs", counts[1][ids], batch, optimize=False)
        tmp = np.einsum("bg,bkgs->bks", counts[2][ids], tmp, optimize=False)
        sums = np.einsum("bs,bks->bk", counts[3][ids], tmp, optimize=False)
        distribution[ids] = sums / np.prod(sizes[1:])
    errors = distribution.std(axis=0, ddof=1)
    ratios = np.divide(np.abs(distribution-point), errors, out=np.zeros_like(distribution),
                       where=errors > 0)
    critical = float(np.quantile(ratios.max(axis=1), .95, method="higher"))
    precision = {}
    for i, name in enumerate(COLUMNS):
        width = float(errors[i]*critical)
        deleted = {j:[float(v[i].min()), float(v[i].max())] for j,v in drops.items()}
        precision[name] = dict(mean=float(point[i]), bootstrap_sd=float(errors[i]),
                               simultaneous_half_width=width, ratio=width/threshold,
                               leave_one=deleted,
                               reversal=any(min(lo*point[i], hi*point[i]) < 0
                                            for lo,hi in deleted.values()))
    return dict(point=checked, convention=threshold, max_quantile=critical,
                refit_patterns=len(unique), comparisons=precision)


def run(draws=DRAWS):
    seed, matrix, names, blocks, provenance = archival()
    output = dict(draws=draws, provenance=provenance, historical_development_only=True)
    for arm, start in (("one", 0), ("two", 29)):
        groups = range(start, start+12)
        training, altered = fit(matrix, blocks["feedback"][1], names, groups, seed)
        test = [matrix[start+12:start+29, rows] for rows in blocks[arm][1]]
        output[arm] = summarize(arm, test, training, seed, draws)
        output[arm]["terminal_permutation"] = altered
    return output


if __name__ == "__main__":
    print(json.dumps(run(), allow_nan=False, sort_keys=True, indent=2))
