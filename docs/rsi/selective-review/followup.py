"""Descriptive analyses after scoring. No change to the locked pass conditions."""
import json

import contrasts
from rounds import get, need, HERE

DIGEST = "2d6688c457b81e59d051e7247442a73d52efc020dd614c0c6c192b73af0e9a4f"


def sensitivity(results):
    estimates = results["estimates"]
    blocks = {}
    for label, key, pools in (("support", "linked_support", 10),
                              ("combined", "combined", 14),
                              ("terminal", "linked", 4),
                              ("opportunity", "actual.opportunity", 4),
                              ("regret", "actual.regret", 4)):
        for earlier in (0, 3):
            after, before = [estimates[f"g{i}.{key}"] for i in (4,earlier)]
            need(after["denominator"] == before["denominator"] == 768*pools)
            # intervals() sums the three line columns. The first column here
            # already contains all three. Discard the line-specific output.
            blocks[label+"_from_"+str(earlier)] = (
                [[a-b,0,0] for a,b in zip(after["episode"],before["episode"],strict=True)], pools)
    def total(arm):
        return [u+v for u,v in zip(estimates["g4."+arm]["episode"],
                                   estimates["g4."+arm+"_support"]["episode"],strict=True)]
    for arm in ("shuffled", "blind"):
        for kind, pools in [("combined",14), ("support",10)]:
            def amounts(arm):
                return total(arm) if pools==14 else estimates[f"g4.{arm}_support"]["episode"]
            blocks[kind+"_over_"+arm] = (
                [[a-b,0,0] for a,b in zip(amounts("linked"),amounts(arm),strict=True)], pools)
    info = contrasts.intervals(blocks)
    for row in info.values():
        del row["lines"]
        del row["episode"]
    for j in (0,3):
        def hits(k):
            return info[k+"_from_"+str(j)]["numerator"]
        need(hits("combined") == hits("support") + hits("terminal"))
        need(hits("terminal") == hits("opportunity") - hits("regret"))
    return info


def observed(records):
    counts = {}
    for i in range(1,5):
        groups = [[rep["paths"][str(line)]["linked"] for episode in records for rep in episode]
                  for line in range(3)]
        rows = [x for group in groups for x in group]
        def changes(key):
            return sum(x[i][key] != x[i-1][key] for x in rows)
        counts[str(i)] = dict(terminal_by_line=[sum(x[i]["yield_hits"] - x[i-1]["yield_hits"]
                                                     for x in group) for group in groups],
                              support_by_line=[sum(x[i]["support"] - x[i-1]["support"]
                                                   for x in group) for group in groups],
                              changed={k:changes(k) for k in
                                       ("proposal", "action", "retained", "yield_hits")})
    return counts


def main():
    outputs = get(HERE/"score.lock",DIGEST)["outputs"]
    results = get(HERE/"results.json",outputs["results.json"])
    records = []
    for k in range(4):
        name = f"outcomes{k}.json"
        records.extend(get(HERE/name,outputs[name]))
    print(json.dumps(dict(effects=sensitivity(results), paths=observed(records)), sort_keys=True))


if __name__ == "__main__":
    main()
