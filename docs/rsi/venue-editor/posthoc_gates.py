"""Descriptive decomposition after unblinding. No testing or model fitting."""
import json
from pathlib import Path
import numpy as np

from trajectories import e, s, journals, programs, paired_gains, d, source_rows


def divide(rows, counts, early, late):
    """Recombine an early and a late installed editor and judge on the same F."""
    calc = lambda arr: float(journals(arr,counts).mean())
    def matched(gains,gate):
        acts = d.judge(gate,gains)
        return d.value(gains,acts),acts
    def account(g,acts):
        b,c,actual,_ = d.components(g,acts)
        foregone = (acts==0)*(b+c)/2
        reversal = (acts==1)*c/2
        if not np.allclose(actual,(b+c)/2-foregone-reversal,rtol=1.e-12,atol=1.e-11):
            raise ArithmeticError("Return decomposition")
        return np.array([calc((b+c)/2),-calc(foregone),-calc(reversal)])
    x = paired_gains(rows,early)
    y = paired_gains(rows,late)
    before,a = matched(x,early)
    edit_only,_ = matched(y,early)
    gate_only,_ = matched(x,late)
    after,b = matched(y,late)
    terms = account(y,b)-account(x,a)
    edit = ((edit_only-before)+(after-gate_only))/2
    gate = ((gate_only-before)+(after-edit_only))/2
    net = calc(after-before)
    if abs(terms.sum()-net)>1.e-10 or abs(calc(edit)+calc(gate)-net)>1.e-10:
        raise ArithmeticError("Unbalanced contributions")
    return dict(net=net,raw_two_period=float(terms[0]),refusal=float(terms[1]),
                withdrawal=float(terms[2]),editor=calc(edit),judge=calc(gate),
                early=calc(before),both_late=calc(after),only_late_editor=calc(edit_only),
                only_late_judge=calc(gate_only))


def review(root):
    def read(name):
        return json.loads((root/name).read_bytes())
    ledger = read("ledger.json")
    result = {}
    checkpoints = {g:programs(ledger,"real",g,"installed") for g in range(1,e.GENS+1)}
    for name in ("one","two"):
        result[name] = {}
        report = read(f"results-{name}.json")
        for column,target,key in ((0,"adjusted","primary"),(0,"title","title"),(1,"adjusted","descriptor")):
            data = read(f"{name}-{column}.json")
            rows = source_rows(data,target)
            result[name][key] = {}
            for i,j in ((1,5),(3,5),(2,3),(3,4),(4,5)):
                stats = divide(rows,data["blocks"],checkpoints[i],checkpoints[j])
                for g,k in ((i,"early"),(j,"both_late")):
                    value = report[key]["trajectory"][f"real/installed/G{g}"]["policy"]["mean"]
                    if abs(value-stats[k])>1.e-10:
                        raise ValueError("Different installed return")
                result[name][key][f"G{j}-G{i}"] = stats
    return dict(post_hoc=True,units="Brier basis points",panels=result)


if __name__=="__main__":
    print(json.dumps(review(Path(__file__).parent),sort_keys=True,allow_nan=False))
