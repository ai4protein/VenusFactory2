"""Directed out-of-source comparisons of the frozen admission policies."""
from __future__ import annotations

from collections import Counter, defaultdict
from itertools import permutations
from statistics import mean
import argparse
import json

from . import screen_trials as t
from . import score_screening as score
from .screen_release import seal


def directed(deltas, rule, *, decide=t.sc.decision):
    """Count each ordered triple once and delete families in all three roles."""
    if len(deltas) < 4:
        raise ValueError("Insufficient families")
    n = len(deltas)
    actions, errors = Counter(), Counter()
    removed = [0.0]*n
    total = 0.
    for g, a, h in permutations(range(n), 3):
        action = rule if isinstance(rule, str) else decide(rule, deltas[g], deltas[a])
        delta = deltas[h]
        regret = max(delta, 0) - int(action == "accept")*delta
        actions[action] += 1
        errors[t.sc.mistake(action, delta)] += 1
        total += regret
        for i in (g, a, h):
            removed[i] += regret
    size = n*(n-1)*(n-2)
    values = [total/size] + [(total-r)/((n-1)*(n-2)*(n-3)) for r in removed]
    return dict(actions=dict(actions), errors=dict(errors), regret=values)


def analyze(rows, paths):
    pooled = defaultdict(list)
    for r in rows:
        if not (r["n"] >= 100 and r["budget"] == r["n"]//5 and r["positives"] >= 4 and
                0 <= min(r["parent"], r["proposal"]) <= max(r["parent"], r["proposal"])
                <= min(r["positives"], r["budget"])):
            raise ValueError("Invalid directed contrast")
        pooled[r["family"]].append((r["proposal"] - r["parent"]) / r["positives"])
    families = {k: mean(v) for k, v in sorted(pooled.items())}
    deltas = list(families.values())
    out = dict(topics=len(rows), families=families)
    if len(families) < 4:
        return dict(out, excluded="insufficient_families_for_deletion")
    reference = {name: directed(deltas, action) for name, action in (("keep", "reject"), ("replace", "accept"))}
    results, vectors = [], defaultdict(list)
    for arm in t.sc.ARMS:
        for c in t.CHAINS:
            for gen in range(5):
                _, rule = t.current(paths[c, arm][:gen])
                result = directed(deltas, rule)
                vectors[arm, gen].append(result["regret"])
                results.append(dict(arm=arm, chain=c, generation=gen, **result))

    def summary(value):
        if len(families) < 6:
            return {"pp": mean(x[0] for x in value)*100}
        return score.stats(value)

    trajectories = {arm: [summary(vectors[arm, g]) for g in range(5)] for arm in t.sc.ARMS}
    alternatives = dict(G0=vectors["feedback", 0], masked=vectors["masked", 4],
                        keep=[reference["keep"]["regret"]]*6, replace=[reference["replace"]["regret"]]*6)
    differences = {name: summary(score.contrast((1, v), (-1, vectors["feedback", 4])))
                   for name, v in alternatives.items()}
    return dict(out, passive=reference, panel=results, trajectories=trajectories, improvements=differences)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    base = t.BASE / "external"
    seal(t.BASE)
    paths, _ = t.run()
    cohorts = json.loads((base / "cohorts.json").read_bytes())
    out = {str(year): analyze([r for r in cohorts["rows"] if r["year"] == year], paths)
           for year in (2017, 2018)}
    path = base / "directed.json"
    if args.write and not path.exists():
        t.runner.save(path, out)
    if json.loads(path.read_bytes()) != out:
        raise ValueError("External analysis changed")
    for name, detail in out.items():
        print(name, detail["topics"], len(detail["families"]),
              {k: round(v["pp"], 4) for k, v in detail.get("improvements", {}).items()})


if __name__ == "__main__":
    main()
