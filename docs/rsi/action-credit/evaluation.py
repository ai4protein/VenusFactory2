"""Reset all frozen procedures. Recompute results from historical development only."""
from collections import Counter
import hashlib
from math import lcm
import numpy as np

import bank
from bank import ac, check
import pilot as p

MODES = ("linked", "reassigned", "absent")
METRICS = ("U", "P", "Z", "D", "U-Z")
FIXED = {"identity":p.wire(ac.parse(ac.IDENTITY)), "signed":p.wire(ac.parse(ac.SIGNED))}


def weights(data):
    counts = Counter((o.journals, o.source) for o in data.offers)
    unit = lcm(*counts.values())
    return np.array([unit//counts[o.journals, o.source] for o in data.offers], dtype=np.int64)


def pay(actions, b, c):
    return b*(actions != "R") + c*(actions == "A")


def measure(parent, data, fits, formulas):
    """Ordered behavior and corrected / introduced returns at each reset."""
    wt = weights(data)
    denom = int(wt.sum())*400_000
    b = np.asarray([sum(o.b) for o in data.offers], dtype=np.int64)
    c = np.asarray([sum(data.outcomes[o.key]) for o in data.offers], dtype=np.int64)
    check(int(wt.sum())*40*ac.r.s.SCALE < 2**63, "Overflow")
    old = np.asarray(ac.votes(ac.Update(parent, ac.IDENTITY, None), data.offers))
    baseline = pay(old, b, c)
    policies = {}
    for index, formula in enumerate(formulas):
        rows = {}
        for mode in MODES:
            inputs = fits[mode] if mode != "absent" else [None]
            h = hashlib.sha256()
            changes = 0
            rewards = []
            costs = {k:[0, 0] for k in "RWA"}
            for ev in inputs:
                actions = np.asarray(ac.votes(ac.Update(parent, formula, ev), data.offers))
                h.update("".join(actions.tolist()).encode("ascii"))
                changes += int(wt @ (old != actions))
                diff = (pay(actions, b, c)-baseline)*wt
                rewards.append(int(diff.sum()))
                for k in costs:
                    part = diff[old == k]
                    costs[k][0] += int(np.maximum(part, 0).sum())
                    costs[k][1] += int(np.maximum(-part, 0).sum())
            check(sum(x-y for x,y in costs.values()) == sum(rewards), "Attribution")
            rows[mode] = dict(hash=h.hexdigest(), changed=changes, total_weight=len(inputs)*int(wt.sum()),
                              net=rewards, corrections=costs, divisor_per_fit=denom)
        policies[str(index)] = rows
    return policies


def returns(policy):
    def mean(r):
        return sum(r["net"])/(len(r["net"])*r["divisor_per_fit"])
    u, mis, absent = (mean(policy[k]) for k in MODES)
    return np.asarray([u, mis, absent, u-mis, u-absent])


def arm_scores(ledger, formulas, scores, installed):
    """Output shape within each arm is path, generation, starting judge, metric."""
    def lookup(row):
        name = row["installed" if installed else "submitted"] or FIXED["identity"]
        return [returns(scores[k][str(formulas.index(name))]) for k in ac.PARENTS]
    arms = p.MAIN if installed else p.MAIN+p.EXTRA
    return {a: np.asarray([[lookup(row) for row in ledger["lines"][f"{path}-{a}"]]
                           for path in range(4)]) for a in arms}


def contrasts(grid):
    def stages(x):
        return x[:, [2, 4]] - x[:, [0, 2]]
    d = stages(grid["inherit"])
    outputs = {"increment": d, "vs_restart":d-stages(grid["restart"]), "vs_sham":d-stages(grid["sham"])}
    if "repeat" in grid:
        outputs.update(repeat_vs_inherit=grid["repeat"]-grid["inherit"][:, 4:5],
                       resetdraw_vs_restart=grid["resetdraw"]-grid["restart"][:, 4:5],
                       redraw_vs_G3=grid["repeat"]-grid["inherit"][:, 2:3],
                       redraw_vs_resetdraw=grid["repeat"]-grid["resetdraw"])
    return {k:dict(overall=v.mean((0, 2)).tolist(), by_parent=v.mean(0).tolist(),
                   by_path=v.mean(2).tolist()) for k,v in outputs.items()}


def breakdown(grid):
    return {k:dict(overall=v.mean((0, 2)).tolist(), by_parent=v.mean(0).tolist(),
                   by_path=v.mean(2).tolist()) for k,v in grid.items()}


def tokens(ledger):
    def totals(rows):
        result = {k:dict(known=sum(v[k] for v in rows if v[k] is not None),
                         unknown=sum(v[k] is None for v in rows)) for k in p.COUNTERS+("cost_usd",)}
        result["errors"] = dict(Counter(v["error"] for v in rows if v["error"]))
        result.update(requests=len(rows), reported_models=sum(v["actual_model"] is not None for v in rows),
                      https=sum(bool(v["https_retry"]) for v in rows),
                      reconnections=sum(v["reconnections"] or 0 for v in rows))
        return result
    usage = ledger["usage"]
    physical = totals(list(usage.values()))
    attributed = {a:totals([usage[r["slot"]] for i in range(4)
                           for r in ledger["lines"][f"{i}-{a}"]]) for a in p.MAIN+p.EXTRA}
    return dict(physical=physical, attributed=attributed)


def evaluate(batch, ledger):
    formulas = sorted(set(FIXED.values()) | {r["submitted"] for line in ledger["lines"].values()
                                             for r in line if r["submitted"]})
    summary = dict(formulas=formulas, metrics=list(METRICS), parents=list(ac.PARENTS),
                   controls={k:formulas.index(v) for k, v in FIXED.items()}, usage=tokens(ledger))
    for key, offset in (("first", 40), ("second", 50)):
        data = batch(3, range(offset, offset+10))
        scores = {}
        for parent in ac.PARENTS:
            fits = {m:[bank.evidence(parent, batch(2, [i]), m) for i in range(30, 40)]
                    for m in MODES[:2]}
            scores[parent] = measure(parent, data, fits, formulas)
            print(key, parent, len(scores[parent]), flush=True)
        result = dict(scores=scores)
        for kind in ("submitted", "installed"):
            grid = arm_scores(ledger, formulas, scores, kind == "installed")
            result[kind] = dict(trajectory=breakdown(grid), comparisons=contrasts(grid))
        summary[key] = result
    return summary


def run():
    ledger = p.run()
    batch, _ = bank.load()
    report = evaluate(batch, ledger)
    report["seal"] = p.digest(bank.HERE/"sealed.json")
    path = bank.HERE/"results.json"
    if not path.exists():
        p.runner.save(path, report)
    check(p.read(path) == report, "Evaluation changed")


if __name__ == "__main__":
    run()
