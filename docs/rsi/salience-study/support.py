"""Describe control methods and support using only development journal panels."""
import argparse
import json
from pathlib import Path

import numpy as np

from agent.scientist.evidence_lab import salience as s

PARENTS = ("adjusted", "title")
ROOT = Path(__file__).resolve().parent
SHRINK = [0.0625, 0.125, 0.25, 0.5, 1.]
CONTROL = {"unchanged": 0, "pooled": "m", "stratified":"d",
           "quarter": ["mul",0.25,"d"],
           "partial": ["add",["mul",0.125,"d"],["mul",0.125,"m"]],
           "agree": ["pos",["mul","u","v"],["mul",0.5,"d"],0]}


def weights(counts):
    return np.repeat(1/np.asarray(counts,dtype=float),counts)/len(counts)


def journals(values, counts):
    if sum(counts) != values.shape[-1] or min(counts) <= 0:
        raise ValueError("Bad journal partition")
    return np.add.reduceat(values, np.cumsum([0,*counts[:-1]]),axis=-1)/np.array(counts)


def source_rows(panel,name):
    rows = np.asarray(panel["statistics"][name],dtype=np.int64)
    if rows.shape != (sum(panel["blocks"]),8,3,2):
        raise ValueError("Invalid panel")
    return rows


def basis(f):
    """Return predictors with shape (block, stratum, feature)."""
    env = s.context(f)
    d,m,n,u,v = (env[k] for k in "dmnuv")
    z = np.ones_like(d)
    return np.stack((z,d,m*z,d*n/25,m*n/25,d*(u*v>0),d*abs(d),
                     d*(env["k"]==0),d*(env["k"]==1)),axis=-1)


def train_reference(rows, counts):
    """Exact, fixed full-history least-squares procedure. No trial selection."""
    x = basis(rows[:,:2])
    # Fit the Brier gain on subsequent dev articles only. Equal journal weights.
    target = rows[:,2:].mean(axis=1) / s.SCALE
    w = weights(counts)[:,None] * (s.context(rows[:,:2])["n"]>0)
    A = np.einsum("ij,ijk,ijl->kl",w*target[...,1],x,x)
    b = np.einsum("ij,ijk->k",w*target[...,0]/2,x)
    return np.linalg.solve(A+0.0001*np.eye(len(b)),b).round(10)


def regression(coef, f):
    value = basis(f) @ coef
    return np.where(s.context(f)["n"]>0,np.rint(np.clip(value,-1,1)*10000),0).astype(np.int64)


def anchors(rows, counts):
    # A fixed hyperparameter search. The same weights are used for both stages.
    out = {}
    for d in SHRINK:
        for m in (0., *SHRINK):
            prog = dict(s.DEFAULT, edit=["add",["mul",d,"d"],["mul",m,"m"]])
            _,gain,_,used = s.apply(prog,rows)
            scores = (gain[:,4:].mean(axis=-1), used/4)
            for name,values in zip(("offer","deploy"),scores):
                score = float(journals(values,counts).mean())
                if name not in out or score > out[name]["score"]:
                    out[name] = dict(score=score,program=prog)
    return out


def policies(rows,counts):
    return dict(grid=anchors(rows,counts),regression=train_reference(rows,counts).tolist())


def describe(gain, action, counts):
    b,c = gain[:,2:4].mean(1),gain[:,4:6].mean(1)
    value = s.utility(gain,action)/4
    def estimate(values):
        x = journals(values,counts)/100000
        return dict(bp=round(float(x.mean()),6),
                    sd=round(float(x.std(ddof=1)),6),
                    positive=int((x>0).sum()), negative=int((x<0).sum()))
    out = dict(proposed=estimate(c), deployed=estimate(value),
               regret=estimate(np.maximum.reduce([np.zeros_like(b),b,b+c])/2-value))
    for i,k in enumerate("RWA"):
        ok = action == i
        out[k] = dict(count=int(ok.sum()),
                      positive=int((journals(ok*(c>0).astype(float),counts)>0).sum()),
                      negative=int((journals(ok*(c<0).astype(float),counts)>0).sum()))
    return out


def summarize(panel):
    reports = {}
    counts = panel["blocks"]
    for name in PARENTS:
        rows = source_rows(panel,name)
        rules = {k:dict(s.DEFAULT,edit=v) for k,v in CONTROL.items()}
        extra = policies(rows,counts)
        rules.update({"grid_"+k:v["program"] for k,v in extra["grid"].items()})
        options = {}
        for k,program in rules.items():
            _,gain,action,_ = s.apply(program,rows)
            options[k] = describe(gain,action,counts)
        delta = regression(extra["regression"],rows[:,:2])
        g = s.improvements(delta,rows[:,2:])
        options["regression"] = describe(g,s.decide(s.DEFAULT,g[:,:2],g[:,2:4]),counts)
        loss = np.asarray(panel["parents"][name])
        if loss.shape != (len(rows),6):
            raise ValueError("Parent period mismatch")
        ref = journals(loss[:,2:].mean(axis=1),counts)/s.SCALE
        signs = [options["quarter"][a][k] for a in "RWA" for k in ("positive","negative")]
        reports[name] = dict(brier=float(ref.mean()), models=extra, reports=options,
                             support=min(signs), adequate=min(signs)>=6)
    return dict(n_journals=len(counts),n_blocks=sum(counts), by_parent=reports)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--private", action="store_true")
    local = parser.parse_args().private
    folder = ROOT.parents[3]/"salience-validation" if local else ROOT
    summary = summarize(json.loads((folder/"development.json").read_bytes()))
    content = (json.dumps(summary,sort_keys=True,allow_nan=False,indent=2)+"\n").encode()
    target = folder/"support.json"
    if local and not target.exists():
        with target.open("xb") as out:
            out.write(content)
    if target.read_bytes().replace(b"\r\n",b"\n") != content:
        raise ValueError("Support replay differs")
    for parent,stats in summary["by_parent"].items():
        print(parent,stats["brier"],"minimum directional support",stats["support"])
        for k,r in stats["reports"].items():
            print(k,r["proposed"]["bp"],r["deployed"]["bp"],
                  " ".join("%s%d/%d"%(a,r[a]["positive"],r[a]["negative"]) for a in "RWA"))
