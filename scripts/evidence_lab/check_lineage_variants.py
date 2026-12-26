"""Recompute online references, G1-context portfolios and memory ablations.

Only the independent numerical replay is imported. Inputs are in memory and
are never modified. Credits use the integer scale of the archived ranking rows.
"""
from scripts.evidence_lab.check_lineage import _average, _memory, _vector, replay


_PATHS = tuple(str(i) for i in range(1, 13))
_REFERENCES = ("leader", "uniform", "history", "first", "local")
_VARIANTS = ("no_memory", "no_generator", "no_decision", "no_withdraw")


def _check(condition, reason):
    if not condition:
        raise ValueError(reason)


def _same(values, expected, name):
    _vector(values, len(expected))
    _check(list(values) == expected, name)


def _steps(group):
    _check(type(group) in (list, tuple) and len(group) == 6, "Expected six queries")
    for pools in group:
        _check(type(pools) in (list, tuple) and len(pools) == 9, "Expected nine pools")
        for index in (0, 3, 6):
            x, y, z = pools[index:index+3]
            for row in (x, y, z):
                _vector(row, 16, (0, 10000))
            yield pools[:index], x, y, z


def _references(prior, group):
    """The first two online rules differ on whether X has been observed."""
    def pick(totals):
        return min(range(16), key=lambda k: (-totals[k], -prior[k], k))

    history = [prior]*4
    points = dict.fromkeys(_REFERENCES, 0)
    for local, x, y, z in _steps(group):
        payout = [a+b for a, b in zip(y, z, strict=True)]
        points["uniform"] += 25*sum(payout)
        vectors = {
            "leader": prior,
            "history": list(map(sum, zip(*history, strict=True))),
            "first": x,
            "local": list(map(sum, zip(*local, x, strict=True))),
        }
        for k, scores in vectors.items():
            points[k] += 400*payout[pick(scores)]
        history.extend((x, y, z))
    return points


def _masked(rule, name):
    """Suppress inputs, allowing all later states to evolve under the new decisions."""
    altered = dict(rule)
    if name in ("no_memory", "no_generator"):
        altered["generate"] = [*rule["generate"][:5], 0, 0, 0]
    if name in ("no_memory", "no_decision"):
        altered["trial"] = [*rule["trial"][:4], 0, 0, 0, rule["trial"][7]]
        altered["review"] = [*rule["review"][:5], 0, 0, 0, rule["review"][8]]
    if name == "no_withdraw":
        # The positive intercept acts only on admitted trials, never on a refusal.
        altered["review"] = [0]*8 + [1]
    return altered


def _portfolio(rule, features, prior):
    def key(k):
        value = sum(w*column[k] for w, column in zip(rule["generate"], features, strict=True))
        return -value, -prior[k], k

    ordered = sorted(range(16), key=key)
    weights = [0]*16
    for i, mass in enumerate(rule["mass"]):
        weights[ordered[i]] = mass
    return weights


def _matched(rules, prior, group):
    """Reconstruct pre-decision states from the completed G1 trace only."""
    baseline = replay(rules[0], prior, group)
    earned = [0]*5
    different = [0]*5
    records = {k: [] for k in "RAW"}
    observed = []
    for (local, x, y, z), event in zip(_steps(group), baseline, strict=True):
        _, initial, _, _, delta_z, branch, _ = event
        shifts = [_memory(records[k])[0] for k in "RAW"]
        features = [prior, _average(observed), _average(local), local[-1] if local else [0]*16,
                    x, *shifts]
        for j, rule in enumerate(rules):
            weights = _portfolio(rule, features, prior)
            if j == 0:
                _check(weights == initial, "G1 portfolio did not reproduce its own reference")
            different[j] += weights != initial
            earned[j] += 4*sum(w*(a+b) for w, a, b in zip(weights, y, z, strict=True))
        # No later checkpoint can contribute an action or an observation here.
        missed = delta_z < 0 if branch == "A" else delta_z > 0
        residual = [b-a for a, b in zip(x, z, strict=True)]
        records[branch].append((residual, delta_z) if missed else None)
        observed.extend((x, y, z))
    return earned, different


def _rules(history):
    _check(len(history) == 5, "Expected five retained checkpoints")
    rules = [entry["retained"] for entry in history]
    for rule in rules:
        for key, size in (("generate", 8), ("trial", 8), ("review", 9)):
            _vector(rule[key], size, (-100, 100))
        mass = _vector(rule["mass"], 4, (0, 100))
        _check(list(mass) == sorted(mass, reverse=True) and sum(mass) == 100, "Invalid mass")
    return rules


def verify(prior, groups, ledger, scores):
    """Check ranking variants without calling the scoring driver or loading a file."""
    try:
        _vector(prior, 16, (0, 10000))
        n = len(groups)
        _check(n > 0 and type(scores["groups"]) is int and scores["groups"] == n, "Group count")
        _check(type(scores["unit"]) is int and scores["unit"] == 36*100*400, "Ranking scale")
        _check(set(scores["reference"]) == set(_REFERENCES), "Reference inventory")
        _check(set(scores["variants"]) == set(_VARIANTS), "Ablation inventory")
        by_path = [scores["common"], scores["changed"], *scores["variants"].values()]
        _check(all(set(d) == set(_PATHS) for d in by_path), "Path inventory")
        baseline = [_references(prior, group) for group in groups]
        for name in _REFERENCES:
            _same(scores["reference"][name], [row[name] for row in baseline], "Reference "+name)

        # Gate parameters do not enter the inner policy. Cache only after
        # masking and keep the cache local to this single call and group order.
        cache = {}
        for p in _PATHS:
            rules = _rules(ledger["histories"][p+"-adaptive"])
            matched = [_matched(rules, prior, group) for group in groups]
            changed = [sum(counts[i] for _, counts in matched) for i in range(5)]
            _same(scores["changed"][p], changed, "Changed portfolios on path "+p)
            _check(all(len(d[p]) == 5 for d in by_path), "Checkpoint inventory")
            for i, rule in enumerate(rules):
                _same(scores["common"][p][i], [values[i] for values, _ in matched],
                      f"Common portfolios on path {p} G{i+1}")
                for name in _VARIANTS:
                    masked = _masked(rule, name)
                    signature = tuple(tuple(masked[k]) for k in ("generate", "mass", "trial", "review"))
                    if signature not in cache:
                        cache[signature] = [4*sum(event[-1] for event in replay(masked, prior, group))
                                            for group in groups]
                    _same(scores["variants"][name][p][i], cache[signature], f"{name} path {p} G{i+1}")
    except (AttributeError, IndexError, KeyError, TypeError) as exc:
        raise ValueError("Malformed ranking variant inputs") from exc
    return dict(groups=n, paths=12, generations=5, reference_cells=5*n, online_cells=3*n,
                common_cells=60*n, changed_cells=60, variant_cells=240*n,
                anchor_checks=12*18*n, matched_portfolios=60*18*n, distinct_masked_programs=len(cache))
