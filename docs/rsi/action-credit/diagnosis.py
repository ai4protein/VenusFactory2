"""Stage contributions to observed returns on the same cases across generations."""
from collections import Counter
from hashlib import sha256
from math import isclose
from pathlib import Path

import numpy as np

import bank
from bank import ac, check
import evaluation as ev
import pilot as p

HERE = Path(__file__).resolve().parent
PAIRS = [(0,1), (1,2), (2,3), (3,4), (0,2), (2,4)]


def score(record):
    return sum(record["net"])/(len(record["net"])*record["divisor_per_fit"])


def stage(x, y, b, c, w):
    """Group exact weighted contributions by old and new action."""
    check(x.shape == y.shape == b.shape == c.shape == w.shape, "Unmatched trial arrays")
    check(np.isin(x, list("RWA")).all() and np.isin(y, list("RWA")).all(), "Bad action")
    check(w.dtype == np.int64 and np.all(w > 0) and int(w.sum())*40*ac.r.s.SCALE < 2**63,
          "Unsafe weight")
    check(all(v.dtype == np.int64 and np.all(v <= 20*ac.r.s.SCALE)
              and np.all(v >= -20*ac.r.s.SCALE) for v in (b,c)), "Gain range")
    entrant = (y != "R").astype(np.int64)-(x != "R")
    entry = entrant*(b+np.maximum(c,0))*w
    stay = ((y == "A").astype(np.int64)-(x == "A"))*c*w - entrant*np.maximum(c,0)*w
    delta = (ev.pay(y,b,c)-ev.pay(x,b,c))*w
    check(np.array_equal(entry+stay, delta), "Stage mismatch")
    result = {}
    for a in "RWA":
        for d in "RWA":
            mask = (x == a) & (y == d)
            def aggregate(v):
                return [int(np.maximum(v[mask], 0).sum()), int(np.maximum(-v[mask], 0).sum())]
            result[a+d] = dict(weight=int(w[mask].sum()), net=int(delta[mask].sum()),
                               entry=aggregate(entry), continuation=aggregate(stay))
    return result


def table(outcomes):
    cells = {}
    for trans, values in outcomes.items():
        entry = sum(r["net"] for k,r in values.items())
        total = sum(r["weight"] for r in values.values())
        flip = sum(r["weight"] for k,r in values.items() if k[0] != k[1])
        def change(name):
            return [(sum(r[name][i] for r in values.values()))/(400_000*total) for i in (0,1)]
        cells[trans] = dict(changed=flip/total, gain=entry/(400_000*total),
                            entry=change("entry"), continuation=change("continuation"))
    return cells


def allocation(ledger, formulas):
    code = {f:i for i,f in enumerate(formulas)}
    identity = code[ev.FIXED["identity"]]
    result = {}
    for key, line in ledger["lines"].items():
        if key.split("-")[1] in p.EXTRA:
            continue
        for name in ("submitted","installed"):
            ids = [code[r[name]] if r[name] else identity for r in line]
            for i,j in PAIRS:
                result[f"{key}/{name}/{i+1}-{j+1}"] = (ids[i],ids[j])
        for r in line:
            if r["submitted"] is not None:
                result[f"{key}/offer/{r['generation']}"] = (code[r["parent"]],code[r["submitted"]])
    return result


def replay(batch, data, parent, programs, registered, queries):
    records = [bank.evidence(parent, batch(2,[i]), "linked") for i in range(30,40)]
    actions = {}
    for i in sorted({v for pair in queries for v in pair}):
        ordered = [label for h in records
                   for label in ac.votes(ac.Update(parent, programs[i], h), data.offers)]
        check(sha256("".join(ordered).encode("ascii")).hexdigest() ==
              registered[str(i)]["linked"]["hash"], "Unmatched actions")
        actions[i] = np.asarray(ordered)
    b = np.tile([sum(o.b) for o in data.offers], len(records)).astype(np.int64)
    c = np.tile([sum(data.outcomes[o.key]) for o in data.offers], len(records)).astype(np.int64)
    w = np.tile(ev.weights(data), len(records))
    changes = {f"{i}-{j}":stage(actions[i], actions[j], b, c, w) for i,j in queries}
    compact = table(changes)
    returns = {n:score(r["linked"]) for n,r in registered.items()}
    for i,j in queries:
        check(isclose(compact[f"{i}-{j}"]["gain"], returns[str(j)]-returns[str(i)],
                      abs_tol=1e-13), "Return mismatch")
    return changes, compact


def summary(which, ledger, measures, mapping, records):
    def average(label):
        return sum(d[label] for d in records)/len(records)
    report = {}
    for arm in p.MAIN:
        details = []
        for g in range(5):
            for path in range(4):
                key = f"{path}-{arm}"
                trial = ledger["lines"][key][g]
                def value(field):
                    f = trial[field]
                    if f is None:
                        return 0.
                    return average(str(which.index(f)))
                installed, submitted = value("installed"), value("submitted")
                name = mapping.get(f"{key}/offer/{g+1}")
                delta = submitted-value("parent") if name else None
                details.append(dict(g=g+1, path=path, vote=trial["vote"], audit=trial["audit"],
                                    installed=installed, submitted=submitted,
                                    selection=installed-submitted, linked_change=delta,
                                    changed=np.mean([r[name]["changed"] for r in measures]).item()
                                    if name else None,
                                    retained_parent=trial["installed"] == trial["parent"]))
        def contrasts(kind, i, j):
            rows = [r[mapping[f"{k}-{arm}/{kind}/{i+1}-{j+1}"]] for k in range(4)
                    for r in measures]
            return dict(average_change=np.mean([x["gain"] for x in rows]).item(),
                        changed=np.mean([x["changed"] for x in rows]).item(),
                        entry=np.mean([x["entry"] for x in rows], axis=0).tolist(),
                        continuation=np.mean([x["continuation"] for x in rows], axis=0).tolist())
        pairs = {}
        for i,j in PAIRS:
            sub, ins = (contrasts(kind, i, j) for kind in ("submitted", "installed"))
            effect = sum(d["selection"]*((d["g"] == j+1)-(d["g"] == i+1)) for d in details)/4
            check(isclose(sub["average_change"]+effect, ins["average_change"], abs_tol=1e-13),
                  "Selection accounting")
            pairs[f"{i+1}-{j+1}"] = dict(submitted=sub, installed=ins, selection_change=effect)
        valid = [d for d in details if d["vote"]]
        classification = Counter(d["vote"]+("+" if d["linked_change"] > 0 else
                                 "-" if d["linked_change"] < 0 else "0") for d in valid)
        report[arm] = dict(offers=details, transition=pairs, votes=dict(classification),
                           failed=len(details)-len(valid))
    return report


def analyze(batch, report, ledger):
    programs = report["formulas"]
    codes = allocation(ledger, programs)
    mapping = {k:f"{i}-{j}" for k,(i,j) in codes.items()}
    out = dict(mapping=mapping, endpoint="linked")
    for name, start in (("first",40),("second",50)):
        data = batch(3, range(start,start+10))
        result, measures, records = {}, [], []
        for parent in ac.PARENTS:
            scores = report[name]["scores"][parent]
            grid, small = replay(batch, data, parent, programs, scores, sorted(set(codes.values())))
            result[parent] = grid
            measures.append(small)
            records.append({k:score(row["linked"]) for k,row in scores.items()})
        result["summary"] = summary(programs, ledger, measures, mapping, records)
        out[name] = result
    return out


if __name__ == "__main__":
    results = p.read(HERE/"results.json")
    check(results["seal"] == p.digest(HERE/"sealed.json"), "Run seal")
    findings = analyze(bank.load()[0], results, p.run())
    findings["results"] = p.digest(HERE/"results.json")
    path = HERE/"diagnosis.json"
    if not path.exists():
        p.runner.save(path, findings)
    check(p.read(path) == findings, "Mismatch")
