"""Direct effect of using parent carry-forward for a failed submitted slot."""
from collections import Counter
from itertools import product
from pathlib import Path
import numpy as np
import bank
from bank import ac, check
import evaluation as ev
import pilot as p

HERE = Path(__file__).resolve().parent


def envelope(data, parent):
    """Optimistic case-wise bounds, shared by all fits on one scoring panel."""
    initial = ac.votes(ac.Update(parent, ac.IDENTITY, None), data.offers)
    weights = ev.weights(data)
    total = 0
    lower, upper = 0, 0
    for row, label, w in zip(data.offers, initial, weights, strict=True):
        b, c = sum(row.b), sum(data.outcomes[row.key])
        pay = dict(R=0, W=b, A=b+c)
        lower += int(w)*(min(pay.values())-pay[label])
        upper += int(w)*(max(pay.values())-pay[label])
        total += int(w)
    low = lower/(400000*total)
    high = upper/(400000*total)
    return np.asarray([low,low,low,low-high,low-high]), np.asarray([high,high,high,high-low,high-low])


def coefficients(lines, arm, i, j, comparison):
    """Combine uses before bounding. G1 can be a single shared request."""
    counts = Counter()
    for path in range(4):
        for branch, scale in ((arm,1),(comparison,-1)):
            if not branch:
                continue
            for g, sign in ((i,-1),(j,1)):
                row = lines[f"{path}-{branch}"][g-1]
                counts[row["slot"]] += scale*sign
    return {k:v/4 for k,v in counts.items() if v}


def inference(terms, values, limits):
    primary, alternative, low, high = np.zeros((4,5))
    terms_missing = {}
    for slot, weight in terms.items():
        reported, parent, missing = values[slot]
        primary += weight*reported
        alternative += weight*(parent if missing else reported)
        if missing:
            terms_missing[slot] = weight
            left, right = limits
            low += weight*(left if weight > 0 else right)
            high += weight*(right if weight > 0 else left)
        else:
            low += weight*reported
            high += weight*reported
    check((low <= primary+1e-12).all() and (primary <= high+1e-12).all() and
          (low <= alternative+1e-12).all() and (alternative <= high+1e-12).all(), "Bounds")
    return dict(primary=primary.tolist(), parent=alternative.tolist(),
                change=(alternative-primary).tolist(), lower=low.tolist(), upper=high.tolist(),
                failed_terms=terms_missing)


def audit(batch, ledger, report):
    lookup = {formula:str(i) for i,formula in enumerate(report["formulas"])}
    lines, usage = ledger["lines"], ledger["usage"]
    rows = {}
    for line in lines.values():
        for row in line:
            slot = row["slot"]
            check(row["submitted"] is None if usage[slot]["error"] else row["submitted"] is not None,
                  "Failure accounting")
            check(rows.setdefault(slot,row) == row, "Shared response differs")
    check(set(usage) == set(rows), "Missing response")
    failures = {slot:dict(reason=item["error"], known_tokens=item["total_tokens"])
                for slot,item in usage.items() if item["error"]}
    output = dict(metrics=report["metrics"], failures=failures)
    for panel, start in (("first",40),("second",50)):
        data = batch(3,range(start,start+10))
        limits = np.mean([envelope(data, k) for k in ac.PARENTS],axis=0)
        registered = report[panel]["scores"]

        def value(formula):
            index = lookup[formula or ev.FIXED["identity"]]
            return np.mean([ev.returns(registered[k][index]) for k in ac.PARENTS],axis=0)

        values = {slot:(value(v["submitted"]),value(v["parent"]),slot in failures)
                  for slot,v in rows.items()}
        stats = report[panel]["submitted"]
        comparisons = {}
        for arm, (i,j) in product(p.MAIN, ((1,3),(3,5))):
            for ref in ((None,"restart","sham") if arm == "inherit" else (None,)):
                terms = coefficients(lines, arm, i, j, ref)
                row = inference(terms, values, limits)
                means = stats["trajectory"][arm]["overall"]
                target = np.subtract(means[j-1], means[i-1])
                if ref:
                    target = stats["comparisons"]["vs_"+ref]["overall"][int(i == 3)]
                check(np.allclose(row["primary"], target, rtol=1e-12, atol=1e-12), "Primary changed")
                comparisons[f"{arm}/{ref or 'alone'}/{i}-{j}"] = row
        output[panel] = dict(bounds=limits.tolist(), comparisons=comparisons,
                             parent_at_failure={s:values[s][1].tolist() for s in failures})
    return output


if __name__ == "__main__":
    result = p.read(HERE/"results.json")
    check(result["seal"] == p.digest(HERE/"sealed.json"), "Seal mismatch")
    report = audit(bank.load()[0],p.run(),result)
    report["results"] = p.digest(HERE/"results.json")
    dest = HERE/"failure_bounds.json"
    if not dest.exists():
        p.runner.save(dest, report)
    check(p.read(dest) == report, "Failure check changed")
