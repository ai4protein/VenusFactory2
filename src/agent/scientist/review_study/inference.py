"""Paired, crossed bootstrap for journal-level mean Brier scores in three domains."""

import numpy as np

ARMS = ("adaptive", "always", "frozen", "veto", "static", "base")
DOMAINS = ("protein", "imaging", "rehab")
_SHIFTS = ("seen", "unseen")
_SEEDS = 24
_PRIMARY = ("g1_minus_g0", "g2_minus_g1", "g3_minus_g2", "g4_minus_g3", "g4_minus_g0")
_COMPARATORS = ("always", "veto", "static", "base")
_KEYS = (*_PRIMARY, *(f"{arm}_minus_adaptive" for arm in _COMPARATORS), "unseen_minus_seen")
_DRAWS = 50_000
_BATCH = 500
_TAIL = 0.05 / (2 * len(_KEYS))
_EPS = 1e-12


def _losses(loss):
    if not isinstance(loss, dict) or loss.keys() != set(ARMS):
        raise ValueError("Expected the six registered arms")
    for arm in ARMS:
        series = loss[arm]
        if not isinstance(series, list) or len(series) != 5:
            raise ValueError(f"Expected five checkpoints for {arm}")
        if any(type(value) is not float or not 0.0 <= value <= 1.0 for value in series):
            raise ValueError(f"Invalid mean Brier score for {arm}")
    for arm in ("base", "frozen"):
        if loss[arm] != [loss[arm][0]] * 5:
            raise ValueError(f"Changing {arm} control")
    if any(loss[arm][0] != loss["frozen"][0] for arm in ARMS if arm != "base"):
        raise ValueError("The search arms must share G0")
    return [loss[arm] for arm in ARMS]


def _panels(rows):
    """Index the complete seed by journal grid before calculating any statistic."""
    if not isinstance(rows, list):
        raise ValueError("Expected a list of score rows")
    records = {name: {} for name in DOMAINS}
    for row in rows:
        if not isinstance(row, dict) or row.keys() != {"domain", "group", "shift", "seed", "loss"}:
            raise ValueError("Incorrect score fields")
        name, group, shift, seed = row["domain"], row["group"], row["shift"], row["seed"]
        if type(name) is not str or name not in records or type(shift) is not str or shift not in _SHIFTS:
            raise ValueError("Unknown domain or shift")
        if type(group) is not str or not group or group != group.strip():
            raise ValueError("Invalid group identifier")
        if type(seed) is not int or not 0 <= seed < _SEEDS:
            raise ValueError("Invalid seed")
        label, grid = records[name].setdefault(group, (shift, {}))
        if label != shift or seed in grid:
            raise ValueError("Shift changed or seed repeated within a group")
        grid[seed] = _losses(row["loss"])
    panels = {}
    for name, groups in records.items():
        if any(len(grid) != _SEEDS for _, grid in groups.values()):
            raise ValueError(f"Incomplete paired seed grid for {name}")
        panels[name] = {}
        for label in _SHIFTS:
            ids = sorted(g for g, (shift, _) in groups.items() if shift == label)
            if not ids:
                raise ValueError(f"Missing {label} groups in {name}")
            # Axes are seed, group, arm and checkpoint.
            panels[name][label] = np.asarray([[groups[g][1][i] for g in ids] for i in range(_SEEDS)])
    return panels


def _effects(panel):
    """Contrasts are linear, so compute them cell by cell before resampling."""
    loss = dict(zip(ARMS, panel.transpose(2, 0, 1, 3), strict=True))
    adaptive = loss["adaptive"]
    gain = loss["frozen"] - adaptive
    return np.concatenate(
        [
            np.diff(gain, axis=2),
            gain[:, :, -1:] - gain[:, :, :1],
            *(loss[arm][:, :, -1:] - adaptive[:, :, -1:] for arm in _COMPARATORS),
        ],
        axis=2,
    )


def _multiplicity(rng, size):
    indices = rng.integers(0, size, size=(_BATCH, size), dtype=np.int64)
    indices += np.arange(_BATCH)[:, None] * size
    return np.bincount(indices.ravel(), minlength=_BATCH * size).reshape(_BATCH, size)


def _intervals(panels):
    estimate = np.zeros(len(_KEYS))
    samples = np.zeros((_DRAWS, len(_KEYS)))
    rng = np.random.Generator(np.random.PCG64(20261222))
    # One stream in domain order. Each batch draws seeds once, then seen
    # and unseen journal indices. Both strata share each draw's seed counts.
    for name in DOMAINS:
        effects = {s: _effects(panels[name][s]) for s in _SHIFTS}
        total = sum(e.shape[1] for e in effects.values())
        for shift, cells in effects.items():
            estimate[:-1] += cells.mean(axis=(0, 1)) * (cells.shape[1] / total)
            # G0 is identical, hence the fifth contrast is exactly A(4).
            estimate[-1] += cells[:, :, 4].mean() * (1 if shift == "unseen" else -1)

        for start in range(0, _DRAWS, _BATCH):
            batch = samples[start : start + _BATCH]
            seeds = _multiplicity(rng, _SEEDS)
            for shift, cells in effects.items():
                count = cells.shape[1]
                groups = _multiplicity(rng, count)
                # Average the full crossed product without materializing
                # a draw-by-seed-by-group-by-contrast array.
                per_group = np.einsum("bi,igc->bgc", seeds, cells)
                draws = np.einsum("bg,bgc->bc", groups, per_group) / (_SEEDS * count)
                batch[:, :-1] += draws * (count / total)
                batch[:, -1] += draws[:, 4] * (1 if shift == "unseen" else -1)

    estimate /= len(DOMAINS)
    samples /= len(DOMAINS)
    bounds = np.quantile(samples, [_TAIL, 1 - _TAIL], axis=0, method="linear")
    contrasts = {}
    for i, key in enumerate(_KEYS):
        lower, upper = map(float, bounds[:, i])
        contrasts[key] = {
            "estimate": float(estimate[i]),
            "lower": lower,
            "upper": upper,
            "positive": lower > _EPS and upper - lower > _EPS,
        }
    return contrasts


def _means(values):
    return dict(zip(ARMS, np.mean(values, axis=0).tolist(), strict=True))


def summarize(rows):
    """Give each domain equal weight, preserving group proportions within domains.

    Each row pairs all arms at G0 through G4 for one seed and one journal.
    The caller checks the journal roster against the registered split. Uncertainty
    is conditional on these domains and training data.

    Gain is frozen minus adaptive mean Brier score. Four adjacent changes in
    gain and the G4 minus G0 change determine sustained improvement. Four G4
    comparisons subtract adaptive loss from each comparator, including the
    strong baseline. The last contrast compares G4 gains in unseen journals
    with gains in seen journals. All ten share a two-sided Bonferroni correction
    with tail probability 0.05 / 20.
    """
    panels = _panels(rows)
    domain_means = {
        name: np.concatenate([panel[s] for s in _SHIFTS], axis=1).mean(axis=(0, 1)) for name, panel in panels.items()
    }
    contrasts = _intervals(panels)
    return {
        "means": _means(list(domain_means.values())),
        "by_domain": {name: dict(zip(ARMS, scores.tolist(), strict=True)) for name, scores in domain_means.items()},
        "by_shift": {shift: _means([panel[shift].mean(axis=(0, 1)) for panel in panels.values()]) for shift in _SHIFTS},
        "contrasts": contrasts,
        "sustained_supported": all(contrasts[name]["positive"] for name in _PRIMARY),
    }
