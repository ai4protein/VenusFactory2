"""Exact post hoc ceilings for flexibly weighted trials and independent windows."""
from fractions import Fraction as Q
from itertools import combinations
import json

import lag_score
from lag_transfer import avg
from loop import BASE
from reader import digest, require, save, wire

PATHS = [(0,0)]+[(i,j) for i in range(1,5) for j in (0,i)]
SCORED = (6,10,14,18)


def matrix(window):
    values = [Q(n,window["n"]*10**8) for n in window["errors"][:5]]
    h = [[v if i==j else Q() for j in range(5)] for i,v in enumerate(values)]
    for (i,j),delta in zip(combinations(range(5),2),window["distances"],strict=True):
        h[i][j] = h[j][i] = (values[i]+values[j]-Q(delta,window["n"]*10**8))/2
    return h


def stationary(h,face):
    # H w = loss * 1 on the active face, sum(w) = 1.
    n = len(face)
    a = [[h[i][j] for j in face]+[Q(-1),Q()] for i in face]+[[Q(1)]*n+[Q(),Q(1)]]
    for k in range(n+1):
        pivot = next((i for i in range(k,n+1) if a[i][k]),None)
        if pivot is None:
            return None
        a[k],a[pivot] = a[pivot],a[k]
        scale = a[k][k]
        a[k] = [v/scale for v in a[k]]
        for i in range(n+1):
            if i!=k and a[i][k]:
                a[i] = [v-a[i][k]*z for v,z in zip(a[i],a[k],strict=True)]
    w = [Q()]*len(h)
    for i,row in zip(face,a[:-1],strict=True):
        w[i] = row[-1]
    return a[-1][-1],w


def optimum(h):
    for n in range(1,len(h)+1):
        for face in combinations(range(len(h)),n):
            solved = stationary(h,face)
            if solved is None:
                continue
            loss,w = solved
            if min(w)<0:
                continue
            gradient = [sum(row[i]*w[i] for i in face) for row in h]
            if min(gradient)>=loss:
                require(sum(w)==1 and sum(w[i]*gradient[i] for i in face)==loss,
                        "non-stationary support")
                return loss,list(map(str,w))
    raise ValueError("no optimality certificate")


def ceilings(b,c):
    left,right = matrix(b),matrix(c)
    joint = [[(left[i][k]+right[j][m])/2 for k,m in PATHS] for i,j in PATHS]
    base = joint[0][0]
    single = min(joint[t][t] for t in range(len(joint)))
    flex,weights = optimum(joint)
    bmin,bfit = optimum(left)
    cmin,cfit = optimum(right)
    free = (bmin+cmin)/2
    fixed = lag_score.ceiling(b,c)
    eb = avg(lag_score.controls(row)["eb"] for row in (b,c))
    require(free<=flex<=min(base-fixed,single)<=base,"non-nested losses")
    return dict(fixed=str(fixed),single=str(base-single),flex=str(base-flex),free=str(base-free),
                eb=str(base-eb),flex_weights=weights,free_weights=[bfit,cfit])


def run(bank):
    return dict(source=digest(wire(bank)),panels=[
        [ceilings(p["windows"][i],p["windows"][i+1]) for i in SCORED]
        for p in bank["panels"]])


def summarize(result):
    return [{k:avg(Q(row[k]) for row in panel) for k in ("fixed","single","flex","free","eb")}
            for panel in result["panels"]]


if __name__=="__main__":
    bank = json.loads((BASE/"lag_panel.json").read_bytes())
    out = run(bank)
    save(BASE/"bounds.json",out)
    results = summarize(out)
    overall = {k:avg(r[k] for r in results) for k in results[0]}
    for row in results+[overall]:
        print({k:round(float(x),6) for k,x in row.items()})
