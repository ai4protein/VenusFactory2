"""Freeze historical threshold fits before opening the 2019 rank comparisons."""
from __future__ import annotations

import argparse
from collections import defaultdict
from functools import lru_cache
from hashlib import sha256
from itertools import permutations
import json
from math import fsum
from pathlib import Path
from statistics import mean

from . import govern_screening as study, screen_directed, score_screening
from . import screen_2019_corpus as corpus
from agent.scientist.evidence_lab import screen_calibration as calibration

BASE = study.t.BASE / "calibration"
METHODS = ("Chi-Squared", "Log_Likelihood", "Odds_Ratio")
MEAN = dict(study.rules.INITIAL, gate=-10000, carry=50)
# t(5) with two two-sided comparisons, familywise alpha 0.05.
CRITICAL = 3.163381449748609


def commit(base, paths, panels):
    files = [base / "PROTOCOL.md", Path(__file__), Path(corpus.__file__), Path(calibration.__file__),
             study.BASE / "locked.json", study.t.BASE / "locked.json", study.t.BASE / "rankings.json",
             Path(__file__).with_name("fetch_screen_2019.py"), Path(screen_directed.__file__),
             Path(study.rules.__file__), Path(score_screening.__file__)]
    fits = []
    for g in range(1, 5):
        seen = panels[:2*(g-1)]
        for c in study.t.CHAINS:
            current = paths[c, "history"][g-1]["after"]
            fits.append(dict(gen=g, chain=c, blocks=len(seen), current=current,
                             calibrated=calibration.fit(current, seen),
                             simple=calibration.fit(MEAN, seen)))
    return dict(files={p.relative_to(study.t.runner.ROOT).as_posix():
                       sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest() for p in files}, fits=fits)


def designs(base=BASE):
    histories, _ = study.t.run()
    families, panels = study.build(sum(study.t.load(study.t.BASE).values(), []), histories)
    states, _ = study.run()
    if [len(b) for b in families] != [5]*6 + [4]*2 or any(len(b) != 45 for b in panels):
        raise ValueError("Unexpected training sample")
    return commit(base, states, panels)


def annual(rows, fits):
    gains = {method: defaultdict(list) for method in METHODS}
    for r in rows:
        for method in METHODS:
            gains[method][r["family"]].append((r[method]-r["parent"])/r["positives"])
    families = sorted(gains[METHODS[0]])
    if len(families) < 6:
        return dict(families=families, topics=len(rows), failure="insufficient_families")
    data = {key: [mean(v[f]) for f in families] for key, v in gains.items()}

    @lru_cache(None)
    def replay(method, encoded):
        rule = json.loads(encoded)
        return screen_directed.directed(data[method], rule, decide=study.rules.act)

    def contrast(left, right, primary=False):
        result = score_screening.stats(score_screening.contrast((1, left), (-1, right)))
        if primary:
            result["adjusted"] = [result["pp"] + sign*CRITICAL*result["se"] for sign in (-1, 1)]
        return result

    output = []
    for g in range(1, 5):
        versions = sorted((x for x in fits if x["gen"] == g), key=lambda v: v["chain"])
        rates = defaultdict(dict)
        for v in versions:
            raw = v["current"]
            policies = dict(raw=raw, calibrated=v["calibrated"]["rule"], zero=dict(raw, gate=0),
                            original=study.rules.INITIAL, average=MEAN, simple_fit=v["simple"]["rule"],
                            keep="reject", replace="accept")
            for name, rule in policies.items():
                rates[name][v["chain"]] = {k: replay(k, json.dumps(rule, sort_keys=True)) for k in METHODS}

        def vectors(name, group=METHODS):
            return [[mean(col) for col in zip(*(rates[name][i][m]["regret"] for m in group), strict=True)]
                    for i in study.t.CHAINS]

        overall = {k: score_screening.stats(vectors(k)) for k in rates}
        comparisons = {k: contrast(vectors(k), vectors("calibrated"), g == 4 and k in ("raw", "zero"))
                       for k in rates if k != "calibrated"}
        methodwise = {k: {m: contrast(vectors(k, (m,)), vectors("calibrated", (m,))) for m in METHODS}
                      for k in ("raw", "zero")}
        removed = {k: {} for k in methodwise}
        for k in methodwise:
            for m in METHODS:
                group = [key for key in METHODS if key != m]
                removed[k][m] = contrast(vectors(k, group), vectors("calibrated", group))["pp"]
        # Decompose actual net change per opportunity. This is conditional on
        # recorded ranking pairs and on the unchanged subsequent policy states.
        saved, missed, changed, trials = [], [], 0, 0
        for v in versions:
            for d in data.values():
                for x, y, z in permutations(d, 3):
                    trials += 1
                    a = study.rules.act(v["current"], x, y)
                    b = study.rules.act(v["calibrated"]["rule"], x, y)
                    if a == "accept" and b != "accept":
                        changed += 1
                        saved.append(max(0., -z))
                        missed.append(max(0., z))
                    if a != "accept" and b == "accept":
                        raise ValueError("Fitting loosened the original veto")
        decomposition = dict(avoided=100*fsum(saved)/trials, missed=100*fsum(missed)/trials,
                             changed=changed, opportunities=trials)
        if abs(decomposition["avoided"] - decomposition["missed"] - comparisons["raw"]["pp"]) > 1e-9:
            raise ValueError("Loss decomposition mismatch")
        output.append(dict(generation=g, overall=overall, difference=comparisons, by_method=methodwise,
                           omit_method=removed, costs=decomposition))
    return dict(topics=len(rows), families=families, changes=data, generations=output)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--freeze", action="store_true")
    mode.add_argument("--open-cohort", nargs=2, type=Path, metavar=("OLD", "NEW"))
    args = p.parse_args()
    path = BASE / "frozen.json"
    plan = designs()
    if args.freeze:
        study.save(path, plan)
        print("Fits locked without opening new test rankings")
        return
    study.check(json.loads(path.read_bytes()) == plan, "Calibration plan or fits changed")
    cohort_file = BASE / "cohort.json"
    if args.open_cohort:
        result = corpus.corpus(*args.open_cohort)
        if cohort_file.exists():
            study.check(json.loads(cohort_file.read_bytes()) == result, "Cohort changed")
        else:
            study.save(cohort_file, result)
    cohort = json.loads(cohort_file.read_bytes())
    report = annual(cohort["rows"], plan["fits"])
    archive = BASE / "results.json"
    if args.open_cohort and not archive.exists():
        study.save(archive, report)
    study.check(json.loads(archive.read_bytes()) == report, "Results changed")
    print("Topics", report["topics"], "families", len(report["families"]))
    for g in report.get("generations", []):
        print(g["generation"], {k: round(v["pp"], 5) for k, v in g["overall"].items()}, g["costs"])


if __name__ == "__main__":
    main()
