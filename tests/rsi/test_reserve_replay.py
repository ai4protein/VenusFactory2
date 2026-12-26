"""Independent article-level audit of the external feedback contrasts."""
from collections import defaultdict
import csv
from fractions import Fraction
from functools import lru_cache
import io

import pytest

from scripts.evidence_lab import independent_feedback as audit

exact = audit.exact
FOLDER = audit.BASE / "reserve"


def read(path):
    return list(csv.DictReader(io.StringIO(path.read_text(encoding="utf-8"))))


@pytest.mark.parametrize("original", [False, True])
def test_reserve_effects_on_each_article(original):
    prefix = "original" if original else "adaptive"
    base = audit.BASE / "original" if original else audit.BASE
    calls, inputs = audit.locked_inputs(base, original=original)
    panels = audit.articles(inputs)
    trials = {r["slot"]: r for r in read(base / "decisions.csv")}
    assert set(trials) == set(calls)
    sample = read(FOLDER / "records.csv")
    samples = {k: [r for r in group if r["year"] < 2025] for k, group in panels.items()}
    for r in sample:
        for k in ("year", "words", "question", "colon", *audit.FLAGS):
            r[k] = int(r[k])
        samples[r["panel"]].append(r)

    @lru_cache(maxsize=None)
    def losses(p, e, slot):
        policy = exact.START if slot is None else audit.decode(calls[slot])[0]
        return exact.search(samples[p], e, 2025, policy).losses

    # Reconstruct each parent from the previous accepted request, without
    # consulting the trajectories or the fitting code under test.
    active = {}
    values = defaultdict(lambda: defaultdict(list))
    for slot, panel, endpoint, draw, gen, arm in audit.schedule(original=original):
        for a in (audit.ARMS if gen == 1 else (arm,)):
            path = panel, endpoint, draw, a
            before = active.get(path)
            decision = trials[slot]["decision"]
            proposal = before if decision == "failed" else slot
            active[path] = slot if decision == "accept" else before
            parent = losses(panel, endpoint, before)
            candidate = losses(panel, endpoint, proposal)
            selected = losses(panel, endpoint, active[path])
            for uid, v in parent.items():
                values["active", gen, a][uid].append(selected[uid])
                values["proposal", gen, a][uid].append(candidate[uid] - v)
    for r in read(FOLDER / (prefix + "_contrasts.csv")):
        if r["section"] != "all":
            continue
        points = list(map(int, r["checkpoint"].split("-")))
        for kind in ("active", "proposal"):
            def mean(uid, g, arm):
                scores = values[kind, g, arm][uid]
                assert len(scores) == (2 if original else 4)
                return sum(scores, Fraction(0)) / len(scores)

            def score(arm):
                return {t["id"]: sum((1 if i == 0 else -1) * mean(t["id"], g, arm)
                                     for i, g in enumerate(points)) for t in sample}

            diff = exact.paired(sample, score("masked"), score("visible"))
            for suffix, metric in (("", "gain"), ("_se", "se")):
                assert float(r[kind + "_difference" + suffix]) == pytest.approx(diff[metric], rel=0, abs=1e-12)
