"""Synthetic fixtures for comparing independent scoring implementations."""

from functools import lru_cache
from eval_fixture import make_evidence, ARMS, fake_scores, make_author


@lru_cache(maxsize=4)
def simulation(scope=5, flat=False):
    """A three-journal block including a previous failure and unavailable versions."""
    import eval_paths as paths
    import succession

    ev = make_evidence(scope, flat)
    ctx = paths.Context(ev)
    versions = {a: succession.drafts(make_author(scope, a).offers) for a in ARMS}
    reviewers = {a: v[3:5] for a, v in versions.items()}
    runs = {a: paths.decisions(ctx, a, make_author(scope, a), versions[a], reviewers) for a in ARMS}
    menus = {j: ctx.comparisons(j) for j in ev.targets}
    data = {j: {a: runs[a][0][j] for a in ARMS} for j in ev.targets}
    ratings = {j: {a: runs[a][1][j] for a in ARMS} for j in ev.targets}
    ctx.clear()
    return ev, menus, data, ratings, fake_scores(ev.targets, flat)
