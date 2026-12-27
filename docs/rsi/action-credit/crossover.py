"""Recombine entire decision stages without another model call."""
from itertools import product
import numpy as np

import bank
from bank import ac, check, HERE
import evaluation as ev
import pilot as p


def crossed(first, second):
    enter, stay = ac.parse(first), ac.parse(second)
    return p.wire({key:(enter if key.startswith("trial_") else stay)[key] for key in ac.FIELDS})


def mapping(ledger, programs):
    codes = {}
    missing = []
    for path, arm, kind, g in product(range(4), p.MAIN, ("submitted","installed"), (1,3)):
        line = ledger["lines"][f"{path}-{arm}"]
        check(len(line) == 5 and [r["generation"] for r in line] == [1,2,3,4,5], "Trajectory")
        key = f"{path}-{arm}/{kind}/{g}-{g+2}"
        values = [line[h-1][kind] for h in (g, g+2)]
        if None in values:
            check(kind == "submitted", "Absent incumbent")
            missing.append(key)
        codes[key] = [programs.index(v or ev.FIXED["identity"]) for v in values]
    return codes, missing


def reduce_policy(record):
    return {mode:{k:record[mode][k] for k in ("net","hash","divisor_per_fit")}
            for mode in ev.MODES}


def returns(row):
    return ev.returns(row)


def factorial(old, entry, keep, both):
    change = both-old
    first = entry-old
    second = keep-old
    interaction = both-entry-keep+old
    check(np.allclose(first+second+interaction, change, rtol=1e-12, atol=1e-12), "Interaction")
    return np.stack((change, first, second, interaction, both-keep, both-entry))


def score(data, fits, parent, registered, queries, programs):
    pairs = sorted({(a,b) for i,j in queries.values() for a,b in ((i,j),(j,i))})
    hybrids = {(a,b):crossed(programs[a],programs[b]) for a,b in pairs}
    needed = {i for pair in pairs for i in pair}
    expressions = sorted(set(hybrids.values()) | {programs[i] for i in needed})
    raw = ev.measure(parent, data, fits, expressions)
    profiles = {f:reduce_policy(raw[str(k)]) for k,f in enumerate(expressions)}
    for i in needed:
        check(profiles[programs[i]] == reduce_policy(registered[str(i)]), "Endpoint replay mismatch")
    corners = {f"{a}-{b}":profiles[formula] for (a,b), formula in hybrids.items()}
    rows = {}
    for key, (i,j) in queries.items():
        rows[key] = factorial(returns(registered[str(i)]), returns(corners[f"{j}-{i}"]),
                              returns(corners[f"{i}-{j}"]), returns(registered[str(j)]))
    return corners, rows


def analyze(batch, ledger, result):
    programs = result["formulas"]
    pairs, missing = mapping(ledger, programs)
    archive = dict(pairs=pairs, missing=missing, metrics=list(ev.METRICS),
                   effects=["change","entry_only","keep_only","interaction",
                            "entry_after_keep","keep_after_entry"])
    for panel, start in (("first",40),("second",50)):
        data = batch(3,range(start,start+10))
        corners, rows = {}, {}
        for parent in ac.PARENTS:
            fits = {m:[bank.evidence(parent,batch(2,[g]),m) for g in range(30,40)]
                    for m in ev.MODES[:2]}
            corners[parent], rows[parent] = score(
                data, fits, parent, result[panel]["scores"][parent], pairs, programs)
            print(panel, parent, len(corners[parent]), flush=True)
        summary = {}
        for arm, kind, g in product(p.MAIN, ("submitted","installed"), (1,3)):
            suffix = f"{arm}/{kind}/{g}-{g+2}"
            grid = np.stack([[rows[parent][f"{path}-{suffix}"] for parent in ac.PARENTS]
                             for path in range(4)])
            before, after = [result[panel][kind]["trajectory"][arm]["overall"][j-1]
                             for j in (g,g+2)]
            mean = grid.mean((0,1))
            check(np.allclose(mean[0], np.subtract(after,before), rtol=1e-12, atol=1e-12),
                  "Trajectory mismatch")
            summary[suffix] = dict(overall=mean.tolist(), by_parent=grid.mean(0).tolist(),
                                   by_path=grid.mean(1).tolist())
        archive[panel] = dict(corners=corners, summary=summary)
    return archive


if __name__ == "__main__":
    result = p.read(HERE/"results.json")
    check(result["seal"] == p.digest(HERE/"sealed.json"), "Inconsistent seal")
    report = analyze(bank.load()[0],p.run(),result)
    report["results"] = p.digest(HERE/"results.json")
    path = HERE/"crossover.json"
    if not path.exists():
        p.runner.save(path, report)
    check(p.read(path) == report, "Changed factorial replay")
