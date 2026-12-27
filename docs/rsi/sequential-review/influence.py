"""Post hoc checks of concentration and interactions in the recorded replay."""
from itertools import permutations, product
from pathlib import Path
import json
import sys

import replay as study

PANELS = study.HERE / "influence.json"


def score(z, weights, cuts):
    a, b, c, d = z
    selected = 0
    for j, value in enumerate((b, c, d)):
        x = sum(k*w for k, w in zip(z[:j+1], weights[j], strict=True))
        if x <= cuts[j]:
            break
        selected += value
    return selected


def path_effect(family, baseline, new):
    study.need(new["slot"] == baseline["slot"], "unpaired")
    if "evidence" not in new:
        study.need(new == baseline, "missing case changed")
        return [0]*3
    z = new["evidence"]
    weights = study.FAMILIES[family].weights
    values = {}
    for flags in product((0, 1), repeat=3):
        cuts = [(baseline, new)[bit]["cuts"][j] for j, bit in enumerate(flags)]
        values[flags] = score(z, weights, cuts)
    study.need((values[0, 0, 0], values[1, 1, 1]) == (baseline["gain"], new["gain"]), "endpoints")
    effects = [0]*3
    for order in permutations(range(3)):
        bits = [0, 0, 0]
        for j in order:
            current = values[tuple(bits)]
            bits[j] = 1
            effects[j] += values[tuple(bits)] - current
    study.need(sum(effects) == 6 * (new["gain"] - baseline["gain"]), "conservation")
    return effects


def analysis(family, table):
    cases = []
    for name in sorted(table["learn"]):
        paired = zip(table["fixed"][name], table["learn"][name], strict=True)
        for old, r in paired:
            effects = path_effect(family, old, r)
            if r["generation"] == 1:
                study.need(not any(effects), "changed initial vote")
                continue
            cases.append(dict(path=name, generation=r["generation"], credit_six=effects,
                              before=old["action"], after=r["action"], delta=r["gain"] - old["gain"]))

    def summarize(rows):
        credit = [sum(x["credit_six"][i] for x in rows) for i in range(3)]
        return dict(n=len(rows), delta=sum(r["delta"] for r in rows), credit_six=credit,
                    divisor=3*study.MICRO*len(rows))

    omit = {}
    for variable, create in [("path", lambda r:r["path"]), ("writer", lambda r:r["path"][0]),
                             ("slot", lambda r:r["path"]+"-"+str(r["generation"]))]:
        labels = sorted({create(r) for r in cases})
        omit[variable] = {k:summarize([r for r in cases if create(r) != k]) for k in labels}
    return dict(cases=cases, all=summarize(cases), omit=omit)


def main():
    need = study.need
    need(sys.argv[1:] in (["--record"], ["--verify"]), "mode")
    data = study.replay()
    need(data == json.loads(study.OUT.read_bytes()), "replay drift")
    report = {k:analysis(k, v["records"]) for k, v in data["families"].items()}
    raw = (json.dumps(report, sort_keys=True, separators=(",", ":")) + "\n").encode()
    if sys.argv[1] == "--record":
        with PANELS.open("xb") as f:
            f.write(raw)
    need(PANELS.read_bytes() == raw, "influence drift")
    for k, r in report.items():
        print(k)
        all_rows = r["all"]
        print("credit", [round(x/(6*all_rows["divisor"]), 7) for x in all_rows["credit_six"]])
        for label, variants in r["omit"].items():
            measures = {key:x["delta"]/x["divisor"] for key, x in variants.items()}
            bounds = sorted(measures.values())
            print(label, len(variants), round(bounds[0], 7), round(bounds[-1], 7),
                  [key for key, v in measures.items() if v > 0])


if __name__ == "__main__":
    main()
