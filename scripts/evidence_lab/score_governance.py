"""Use the two directed CLEF comparisons only after locking all rule upgrades."""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
from statistics import mean

from . import govern_screening as study
from . import screen_directed as external
from . import score_screening as score

rules = study.rules
SIMPLE = {"gate": -10000, "audit": 0, "carry": 50, "penalty": 0}


def analyze(rows, histories):
    gains = defaultdict(list)
    for r in rows:
        gains[r["family"]].append((r["proposal"] - r["parent"]) / r["positives"])
    d = [mean(gains[f]) for f in sorted(gains)]
    if len(d) < 6:
        raise ValueError("Insufficient families")
    output = []
    data = defaultdict(list)
    for arm in (*study.ARMS, "direct", "simple", "keep", "replace"):
        for g in range(5):
            for c in study.t.CHAINS:
                history = histories[c, arm if arm in study.ARMS else "history"][:g]
                rule = study.state(history)
                if arm == "direct" and history:
                    rule = history[-1]["proposal"] or history[-1]["before"]
                if arm == "simple":
                    rule = SIMPLE
                if arm in {"keep", "replace"}:
                    rule = "reject" if arm == "keep" else "accept"
                result = external.directed(d, rule, decide=rules.act)
                output.append(dict(arm=arm, gen=g, chain=c, rule=rule, **result))
                data[arm, g].append(result["regret"])
    ref = data["history", 4]
    contrasts = {}
    for name, key in (("initial", ("history", 0)), ("state", ("state", 4)), ("direct", ("direct", 4)),
                      ("simple", ("simple", 4)), ("keep", ("keep", 4)), ("replace", ("replace", 4))):
        effect = score.contrast((1, data[key]), (-1, ref))
        contrasts[name] = score.stats(effect, primary=name in ("initial", "state", "direct"))
    for gen in range(1, 5):
        contrasts["G"+str(gen)] = score.stats(score.contrast((1, data["history", gen-1]),
                                                            (-1, data["history", gen])))
    contrasts["acceleration"] = score.stats(score.contrast((2, data["history", 2]),
                                                          (-1, data["history", 0]), (-1, ref)))
    curves = {arm: [score.stats(data[arm, i]) for i in range(5)] for arm in (*study.ARMS, "direct", "simple")}
    return dict(families=sorted(gains), topics=len(rows), panels=output, curves=curves, contrasts=contrasts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    paths, receipts = study.run()
    base = study.BASE
    data = json.loads((study.t.BASE / "external" / "cohorts.json").read_bytes())
    results = {str(year): analyze([r for r in data["rows"] if r["year"] == year], paths) for year in (2017, 2018)}
    decisions = [dict(chain=c, arm=a, gen=i, **x) for (c, a), h in paths.items() for i, x in enumerate(h, 1)]
    for name, obj in (("results", results), ("decisions", decisions)):
        path = base / (name + ".json")
        if args.write and not path.exists():
            study.save(path, obj)
        study.check(json.loads(path.read_bytes()) == obj, "Mismatch: " + name)
    keys = ("id", "version", "effort", "requested", "actual_model", "input_tokens", "output_tokens",
            "total_tokens", "cached_input_tokens", "reasoning_output_tokens", "cost_usd", "seconds",
            "reconnections", "https_retry", "started", "finished", "exit")
    usage = score.csv_text([dict({k: r.get(k) for k in keys},
                                 error=next(t["error"] for t in decisions if t["slot"] == slot))
                            for slot, r in sorted(receipts.items())])
    file = base / "usage.csv"
    if args.write and not file.exists():
        with file.open("x", newline="\n", encoding="utf-8") as f:
            f.write(usage)
    study.check(file.read_bytes() == usage.encode(), "Usage mismatch")
    for year, out in results.items():
        print(year, {k: [round(r["pp"], 4) for r in v] for k, v in out["curves"].items()})
        print({k: round(v["pp"], 5) for k, v in out["contrasts"].items()})


if __name__ == "__main__":
    main()
