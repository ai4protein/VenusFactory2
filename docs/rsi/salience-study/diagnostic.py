"""Development only. Distinguish fitting, future information and decision costs."""
from pathlib import Path
import argparse
import json

import numpy as np

from support import s, ROOT, PARENTS, journals, source_rows, train_reference, regression, anchors


def clairvoyant(tasks, start):
    """A different edit per block with access to future outcomes.

    Within each nonempty stratum of F, the unconstrained quadratic optimum
    is linear/(2*quadratic), projected onto [-1,1]. Not an implementable rule.
    """
    linear, quad = np.moveaxis(tasks[:,start:].astype(float).sum(1),-1,0)
    x = np.divide(linear,2*quad,out=np.sign(linear),where=quad>0)
    x = np.where(tasks[:,:2,:,-1].sum(1)>0,np.clip(x,-1,1),0.)
    return ((linear*x-quad*x*x).sum(1)/(8-start))/100000


def flexible_choice_bound(rows):
    def best(start, end):
        l,q = np.moveaxis(rows[:,start:end].astype(float).mean(1),-1,0)
        d = np.divide(l,2*q,out=np.sign(l),where=q>0)
        d = np.where(rows[:,:2,:,-1].sum(1)>0,np.clip(d,-1,1),0.)
        return (l*d-q*d*d).sum(1)/100000
    return np.maximum.reduce([np.zeros(len(rows)),best(4,6)/2,best(4,8)])


def heldout(rows,counts):
    """The full label history of the focal journal cannot enter the fitting step."""
    idx = np.repeat(np.arange(len(counts)),counts)
    edits = {k:np.zeros((len(rows),3), dtype=np.int64) for k in ("linear","grid_offer","grid_deploy")}
    for j in range(len(counts)):
        fit = rows[idx!=j]
        n = list(counts[:j])+list(counts[j+1:])
        first = rows[idx==j,:2]
        edits["linear"][idx==j] = regression(train_reference(fit,n),first)
        for name,model in anchors(fit,n).items():
            edits["grid_"+name][idx==j] = s.edit(model["program"],first)
    return edits


def assess(rows,counts,delta):
    g = s.improvements(delta,rows[:,2:])
    choice = s.decide(s.DEFAULT,g[:,:2],g[:,2:4])
    b,c = g[:,2:4].mean(1)/100000, g[:,4:].mean(1)/100000
    benefit = s.utility(g,choice)/400000.
    best = np.maximum.reduce([np.zeros_like(b),b,b+c])/2
    def avg(v):
        return round(float(journals(v,counts).mean()),6)
    costs = {}
    for code,key in enumerate("RWA"):
        acted = (choice==code)
        error = acted & ((c < 0) if key=="A" else (c > 0))
        costs[key] = dict(actions=int(acted.sum()), ties=int((acted & (c==0)).sum()),
                          mistakes=int(error.sum()), terminal=avg(abs(c)*error),
                          regret=avg((best-benefit)*acted))
    return dict(proposed=avg(c), deployed=avg(benefit),always=avg((b+c)/2),
                never_withdraw=avg((choice>0)*(b+c)/2), hindsight_gate=avg(best), costs=costs)


def analyze(data):
    answers = {}
    counts = data["blocks"]
    for name in PARENTS:
        rows = source_rows(data,name)
        def average(v):
            return round(float(journals(v,counts).mean()),6)
        results = dict(terminal_future=average(clairvoyant(rows,6)),
                       both_future=average(clairvoyant(rows,4)),
                       flexible_future=average(flexible_choice_bound(rows)))
        edits = heldout(rows,counts)
        edits["quarter"] = s.edit(s.DEFAULT,rows[:,:2])
        for k,d in edits.items():
            results[k] = assess(rows,counts,d)
        answers[name] = results
    return answers


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--private", action="store_true")
    local = parser.parse_args().private
    folder = ROOT.parents[3]/"salience-validation" if local else ROOT
    report = analyze(json.loads((folder/"development.json").read_bytes()))
    content = (json.dumps(report,sort_keys=True,allow_nan=False,indent=2)+"\n").encode()
    target = folder/"diagnostic.json"
    if local and not target.exists():
        with target.open("xb") as out:
            out.write(content)
    if target.read_bytes().replace(b"\r\n",b"\n") != content:
        raise ValueError("Diagnostic replay differs")
    for name, res in report.items():
        print(name,res["terminal_future"],res["flexible_future"])
        for k,v in res.items():
            if isinstance(v,dict):
                print(k,v["proposed"],v["deployed"],v["always"],v["never_withdraw"],v["hindsight_gate"])
