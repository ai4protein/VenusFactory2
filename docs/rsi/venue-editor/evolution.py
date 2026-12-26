"""Transferable calibration programs. All feedback here is development-only."""
from __future__ import annotations
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
PILOT = HERE.parent/"salience-study"
sys.path.insert(0, str(PILOT))

from support import s, source_rows, PARENTS, journals

ARMS = ("real","rotated","same","repeat","masked","hidden","fixed")
GENS = 5
PATHS = 12


def rank(*parts):
    return sha256("|".join(map(str,parts)).encode()).hexdigest()


def inputs(data, seed, path, generation):
    counts = data["blocks"]
    if (not len(counts) or len(counts)%60 or not 1<=generation<=GENS or not 1<=path<=PATHS):
        raise ValueError("Expected equal-sized cohorts and known allocation")
    per_round = len(counts)//GENS
    order = sorted(range(len(counts)), key=lambda i:rank("order",seed,path,i))
    chosen = order[(generation-1)*per_round:generation*per_round]
    offsets = np.cumsum([0]+counts)
    idx = np.concatenate([np.arange(offsets[j],offsets[j+1]) for j in chosen])
    # Base predictions differ, but the two targets use the same articles.
    return np.stack([source_rows(data,n)[idx] for n in PARENTS]), [counts[j] for j in chosen]


def install(parent, offered, block, *, fixed=False):
    """Use the incumbent vote except in the fixed-supervisor control."""
    if offered is None:
        return parent,"failed",[0]*6
    rows,counts = block
    before = s.apply(parent,rows)[3]
    after = s.apply(offered,rows)[3]
    returns = journals((after-before)/4.,counts).mean(axis=0)
    differences = np.rint(returns.reshape(6,-1).mean(1)).astype(np.int64)
    judge = s.DEFAULT if fixed else parent
    act = int(s.decide(judge,differences[:2],differences[2:4]))
    return (offered if act==2 else parent),"RWA"[act],differences.tolist()


def details(program, rows, salt, permute):
    """Reassign C gain only within target, from a complete block to another."""
    d,g,c,_ = s.apply(program,rows)
    a,b,t = g.reshape(2,-1,3,2).mean(axis=-1).transpose(2,0,1)
    aligned = t.copy()
    moved = 0
    if permute:
        for j in range(2):
            indexes = sorted(range(t.shape[1]),key=lambda i:rank("outcome",salt,j,i))
            aligned[j,indexes] = t[j,indexes[1:]+indexes[:1]]
            moved += int(np.sum(aligned[j]!=t[j]))
    planned = s.retain(program,g[...,:2],g[...,2:4])
    counterfactual = np.where(c==0,b+planned*aligned,np.where(c==1,aligned,-aligned))
    wrong = np.where(c==2,aligned<0,aligned>0)
    table = []
    for j in range(2):
        for act in range(3):
            for sign in range(2):
                ok = (c[j]==act) & ((a[j]+b[j]>0)==sign)
                n = int(ok.sum())
                row = [j,"RWA"[act],sign,n,int((ok & wrong[j]).sum())]
                for arr in (a[j],b[j],aligned[j],counterfactual[j]):
                    row.append(round(float(arr[ok].mean())/100000,2) if n else 0)
                for k in range(3):
                    row.append(round(float(np.abs(d[j,ok,k]).mean())/10000,3) if n else 0)
                table.append(row)
    return table,moved


def outer_record(entry, mask):
    """Reveal the outcome of an earlier self-upgrade only after its vote."""
    action = entry["action"]
    if action in ("initial","failed"):
        return None
    values = entry["differences"]
    b, c = sum(values[2:4]), sum(values[4:])
    earned = {"R":0, "W":b, "A":b+c}[action]
    cost = max(0, b, b+c)-earned
    error = "tie" if c==0 else "none"
    if c>0 and action!="A":
        error = "false_refusal" if action=="R" else "false_withdrawal"
    if c<0 and action=="A":
        error = "false_acceptance"
    audit = None if mask else dict(terminal=[x/100000 for x in values[4:]],
                                   error=error, regret=cost/400000)
    return dict(candidate=entry["child"], early=[x/100000 for x in values[:4]], audit=audit)


def question(base, path, generation, feedback, current):
    description = dict(path=path,round=generation,incumbent=current,previous=feedback)
    return base+json.dumps(description,sort_keys=True,separators=(",",":"),allow_nan=False)


def intervention(program, rows, seed, path, g, arm):
    return details(program,rows,rank(seed,path,g),arm in ("rotated","same"))
