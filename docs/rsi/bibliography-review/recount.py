"""Separate numerical recount of completed development panels.

Read only projections with the current authorization and a verified receipt.
Use a full stable sort and independently formed integer candidate columns.
"""
from pathlib import Path
import sys

import numpy as np

import trajectory as chain
import learning as l
import evaluation
import check_path
from tally import digest, wire, need, protect


def count(values,truth):
    need(values.dtype==np.int64,"score type")
    perm = np.argsort(-values,kind="stable")
    order = perm[:5]
    return int(truth[order].sum()),int(len(perm)>5 and values[perm[4]]==values[perm[5]])


def normalized(raw):
    if raw.size==0:
        return raw.copy()
    maxima = raw.max(axis=0)
    maxima[maxima==0] = 1
    return np.floor_divide(1000*raw,maxima)


def generated(columns,weights,interactions):
    scores = sum(x*v for x,v in zip(columns,weights,strict=True))
    for i,j,w in interactions:
        scores += (columns[i]*columns[j]//1000)*w
    return scores


def recount(examples,details,fit,methods,paths):
    shape = len(details)
    width = details[0]["questions"] if details else 0
    hits = np.zeros((shape,15),np.int64)
    ties = np.zeros_like(hits)
    solo = np.zeros((shape,12),np.int64)
    available = np.zeros((shape,4),np.int64)
    payoffs = {k:np.zeros((shape,2),np.int64) for k in paths}
    uniforms = np.zeros(shape)
    total = [0]*shape
    checks = 0
    for g,table,hidden in examples:
        length = len(table.items)
        truth = np.array([i in hidden for i in table.items],dtype=np.bool_)
        available[g] += [min(5,length),len(hidden),int(truth.sum()),int(not hidden)]
        total[g] += 1
        if length:
            uniforms[g] += min(length,5)*int(truth.sum())/length
        columns = tuple(normalized(table.raw).T)
        for j,column in enumerate(columns):
            solo[g,j] += count(column,truth)[0]
        values = [*table.raw.T,*(generated(columns,s,()) for s in fit["slopes"])]
        for j,score in enumerate(values):
            value,tied = count(score,truth)
            hits[g,j] += value
            ties[g,j] += tied
        for pid,path in paths.items():
            main = path[g//4]["weights"]
            pair = methods[pid]["pairs"]
            payoffs[pid][g] += count(generated(columns,main,pair),truth)
        checks += len(paths)+27
    for g,detail in enumerate(details):
        need(total[g]==detail["questions"]==width,"question count")
        need(all(int(available[g,j])==detail[k] for j,k in
                 enumerate(("available","hidden","reachable","empty_hidden"))),"coverage")
        need(hits[g].tolist()==detail["raw"] and ties[g].tolist()==detail["ties"] and
             solo[g].tolist()==detail["normalized"] and float(uniforms[g])==detail["uniform"],
             "comparators")
    baseline = hits[:,fit["reference"]]
    for pid,path in paths.items():
        check_path.verify(methods[pid],path,width)
        for j,row in enumerate(path):
            span = slice(4*j,4*j+4)
            proposed = payoffs[pid][span]
            delta = (solo[span].T-baseline[span]).sum(axis=1)*604800//width
            need(proposed[:,0].tolist()==row["own"] and proposed[:,1].tolist()==row["cutoff_ties"] and
                 baseline[span].tolist()==row["base"] and delta.tolist()==row["solo"],"recount")
    return dict(questions=sum(total),rankings=checks,episodes=sum(map(len,paths.values())))


def verify(vault,g):
    chain.accepted(vault,g)
    _,history,_,_ = chain.advance(vault,g)
    gate = chain.permissions(vault,g)
    stored = chain.data(chain.snapshot(vault,g),None)
    fit = stored["fitted"]
    programs = {l.fingerprint(l.START):l.START}
    for year in history:
        for group in year.values():
            for row in group:
                if row["program"] is not None:
                    p = row["program"]
                    programs[l.fingerprint(p)] = p
    checks = recount(evaluation.examples(vault,stored["panel"],gate),stored["blocks"],fit,
                     programs,stored["paths"])
    if g==1:
        checks["calibration"] = recount(evaluation.examples(vault,"fit",gate),fit["fit"],fit,{}, {})
        winner = max(range(15),key=lambda i:sum(b["raw"][i] for b in fit["fit"]))
        need(winner==fit["reference"],"comparator selection")
    checks["record"] = digest(wire(stored))
    return checks


if __name__=="__main__":
    need(len(sys.argv)==3 and sys.argv[2] in ("1","2","3","4","5"),"generation")
    folder = Path(sys.argv[1])
    audit = verify(folder,int(sys.argv[2]))
    protect(folder/("recount-"+sys.argv[2]+".json"),wire(audit))
    print(audit)
