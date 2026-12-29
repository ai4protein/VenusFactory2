"""Compute leave-one-article-out features using audit labels alone."""
from fractions import Fraction as Q
from functools import lru_cache
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ARCHIVE = HERE.parent / "program-review"
sys.path.insert(0, str(ARCHIVE))
from menu import (AUDIT, DEN, SHRUNK, Selector, article_sse, digest, evidence,
                  labels, menus, need, pack, policies, predictions, read_cases, root, save)
from project import load
from check_folds import verify
sys.path.insert(0, str(ROOT / "src"))
from agent.scientist.evidence_lab.review_signal import Profile, signal

M = 1_000_000
PER_ARTICLE = DEN // 4
CACHE = HERE / "folds.json"


def features(audits, future, observed):
    full = evidence(audits, future, observed)
    errors = tuple(tuple(article_sse(a, observed)) for a in audits)
    folds = []
    for k in range(4):
        columns = []
        for i in (1, 2):
            delta = [errors[0][h]-errors[i][h] for h in range(4) if h != k]
            var = 3*sum(x*x for x in delta) - sum(delta)**2
            columns.append((round(Q(M*sum(delta), 3*PER_ARTICLE)),
                            root(M**2 * var, 18 * PER_ARTICLE**2),
                            round(Q(M*sum(x > 0 for x in delta), 3))))
        folds.append(tuple(x for pair in zip(*columns, strict=True) for x in pair) + full[6:])
    verify(audits, future, observed, folds)
    return full, tuple(folds), errors


def contexts(panel, held):
    sets = menus(held)
    return sets, policies(panel, dict.fromkeys(v for row in sets for v in row))


def project(masked, prior, sets, models):
    need(len(masked) == 2 and all(len(p) == 20 and len(y) == 16 for p, y in masked))
    audit, future = predictions(masked, prior, models)
    return tuple(features(tuple(audit[v] for v in choices),
                          tuple(future[v] for v in choices), labels(masked, 12))
                 for choices in sets)


def build(panel):
    sets, models = contexts(panel, False)
    data = []
    for wave, (real, rotated) in zip(panel["waves"], read_cases(), strict=True):
        out = []
        for j, (paper, a, b) in enumerate(zip(wave, real, rotated, strict=True)):
            masked = [[p, y[:16]] for p, y in paper]
            records = project(masked, panel["prior"], sets, models)
            _, forecast = predictions(masked, panel["prior"], models)
            for (x, _, _), group, left, right in zip(records, sets, a, b, strict=True):
                need(x == left.features == right.features)
                for source, target in ((paper, left), (wave[j-1], right)):
                    costs = tuple(sum(article_sse(forecast[v], labels(source, 16))) for v in group)
                    need(costs == target.losses)
            out.append(records)
        data.append(out)
    return data


@lru_cache(maxsize=250_000)
def choice(reviewer, x):
    return reviewer.choose(x)


def profile(reviewer, records):
    actions = []
    totals = [0]*4
    for x, folds, costs in records:
        actions.append(choice(reviewer, tuple(x)))
        for k, z in enumerate(folds):
            totals[k] += costs[choice(reviewer, tuple(z))][k]
    return Profile(tuple(totals), tuple(actions))


if __name__ == "__main__":
    need(sys.argv[1:] in (["--build"], ["--check"]))
    data = build(load())
    if sys.argv[1] == "--build":
        save(CACHE, data)
    need(pack(data) == CACHE.read_bytes())
    print("development projections", digest(pack(data)), CACHE.stat().st_size)
