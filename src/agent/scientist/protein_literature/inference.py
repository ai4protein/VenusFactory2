"""Paired journal and seed bootstrap for literature screening by domain."""

import numpy as np

DOMAINS = ("engineering", "folding", "structure")
ARMS = ("transfer", "legacy", "always", "frozen", "static", "veto", "base")
_SEEDS = range(24, 48)
_TEMPORAL = ("g1_minus_g0", "g2_minus_g1", "g3_minus_g2", "g4_minus_g3", "g4_minus_g0")
_CONTROLS = ("legacy", "always", "static", "veto")
_GOVERNANCE = tuple(f"{arm}_minus_transfer" for arm in _CONTROLS)
_CONTRASTS = {
    "engineering": (*_TEMPORAL, *_GOVERNANCE),
    "folding": ("folding_g4",),
    "structure": ("structure_g4",),
}
_TAIL = 0.05 / (2 * sum(map(len, _CONTRASTS.values())))
_DRAWS = 50_000
_BATCH = 500
_EPS = 1e-12


def _losses(loss):
    if not isinstance(loss, dict) or loss.keys() != set(ARMS):
        raise ValueError("Expected the seven registered arms")
    for arm in ARMS:
        series = loss[arm]
        if not isinstance(series, list) or len(series) != 5:
            raise ValueError(f"Expected five checkpoints for {arm}")
        if any(type(v) is not float or not 0.0 <= v <= 1.0 for v in series):
            raise ValueError(f"Invalid journal mean Brier score for {arm}")
    for arm in ("base", "frozen"):
        if loss[arm] != [loss[arm][0]] * 5:
            raise ValueError(f"Changing {arm} control")
    if any(loss[arm][0] != loss["transfer"][0] for arm in ARMS if arm != "base"):
        raise ValueError("The search arms must share G0")
    return [loss[arm] for arm in ARMS]


def _panels(rows):
    """Check the complete paired seed grid. The caller verifies the journal roster."""
    if not isinstance(rows, list):
        raise ValueError("Expected a list of score rows")
    records = {domain: {} for domain in DOMAINS}
    for row in rows:
        if not isinstance(row, dict) or row.keys() != {"domain", "group", "seed", "loss"}:
            raise ValueError("Incorrect score fields")
        domain, group, seed = row["domain"], row["group"], row["seed"]
        if type(domain) is not str or domain not in records:
            raise ValueError("Unknown domain")
        if type(group) is not str or not group or group != group.strip():
            raise ValueError("Invalid journal identifier")
        if type(seed) is not int or seed not in _SEEDS:
            raise ValueError("Invalid seed")
        grid = records[domain].setdefault(group, {})
        if seed in grid:
            raise ValueError("Repeated journal and seed within domain")
        grid[seed] = _losses(row["loss"])
    panels = {}
    for domain, journals in records.items():
        if not journals or any(len(grid) != len(_SEEDS) for grid in journals.values()):
            raise ValueError(f"Incomplete paired seed grid for {domain}")
        ids = sorted(journals)
        # Seed by journal by arm by checkpoint.
        panels[domain] = np.asarray([[journals[j][s] for j in ids] for s in _SEEDS])
    return panels


def _effects(domain, panel):
    """Compute paired contrasts in each seed and journal cell before resampling."""
    loss = dict(zip(ARMS, panel.transpose(2, 0, 1, 3), strict=True))
    transfer = loss["transfer"]
    gain = loss["frozen"] - transfer
    if domain != "engineering":
        return gain[:, :, -1:]
    return np.concatenate(
        [
            np.diff(gain, axis=2),
            gain[:, :, -1:] - gain[:, :, :1],
            *(loss[arm][:, :, -1:] - transfer[:, :, -1:] for arm in _CONTROLS),
        ],
        axis=2,
    )


def _multiplicity(rng, size):
    indices = rng.integers(0, size, size=(_BATCH, size), dtype=np.int64)
    indices += np.arange(_BATCH)[:, None] * size
    return np.bincount(indices.ravel(), minlength=_BATCH * size).reshape(_BATCH, size)


def _intervals(domain, panel, rng):
    cells = _effects(domain, panel)
    n_seeds, n_journals, n_effects = cells.shape
    samples = np.empty((_DRAWS, n_effects))
    for start in range(0, _DRAWS, _BATCH):
        seeds = _multiplicity(rng, n_seeds)
        journals = _multiplicity(rng, n_journals)
        # Average the full crossed product. Every contrast shares the same draws.
        weighted = np.einsum("bi,ijc->bjc", seeds, cells)
        samples[start : start + _BATCH] = np.einsum("bj,bjc->bc", journals, weighted) / (n_seeds * n_journals)

    estimate = cells.mean(axis=(0, 1))
    bounds = np.quantile(samples, [_TAIL, 1 - _TAIL], axis=0, method="linear")
    contrasts = {}
    for i, name in enumerate(_CONTRASTS[domain]):
        lower, upper = map(float, bounds[:, i])
        contrasts[name] = {
            "estimate": float(estimate[i]),
            "lower": lower,
            "upper": upper,
            "positive": lower > _EPS and upper - lower > _EPS,
        }
    return contrasts


def summarize(rows):
    """Estimate within-domain changes in journal mean Brier scores.

    Gain is frozen minus transfer loss. In engineering, sustained improvement
    requires positive intervals for all four successive changes and G4 minus G0.
    Governance requires an advantage at G4 over each of four comparison arms.
    Folding and structure contribute separate G4 gains. All eleven intervals
    share one two-sided Bonferroni correction with tail probability 0.05 / 22.
    """
    panels = _panels(rows)
    rng = np.random.Generator(np.random.PCG64(20261223))
    by_domain, contrasts = {}, {}
    for domain in DOMAINS:
        panel = panels[domain]
        by_domain[domain] = dict(zip(ARMS, panel.mean(axis=(0, 1)).tolist(), strict=True))
        contrasts.update(_intervals(domain, panel, rng))
    return {
        "by_domain": by_domain,
        "contrasts": contrasts,
        "sustained_supported": all(contrasts[name]["positive"] for name in _TEMPORAL),
        "governance_supported": all(contrasts[name]["positive"] for name in _GOVERNANCE),
    }
