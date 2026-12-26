"""Independent exact-rational G5 diagnostic from already-open numerical archives.

Run with python -E -S -B independent.py. It emits statistics and action codes.
The score and regression implementation has no dependency on any other script.
"""
from collections import Counter, defaultdict
from fractions import Fraction as Q
from functools import lru_cache
import json
from math import lcm
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]/"lineage-study"
ARMS = ("adaptive", "blind", "fixed", "mixed")
PATHS = tuple(range(1,13))
UNIT = 1440000
PER_OFFER = 4*UNIT  # B and C are each the sum of two equally weighted groups.
STATIC = ("refuse", "retain", "gate", "H", "pooled", "development")
MODELS = ("learned", "historical", "rotated")


def require(ok):
    if not ok:
        raise ValueError("Unexpected data format or inconsistent scores")


def series(year, histories):
    panel=json.loads((ROOT/f"{year}_rank.json").read_bytes())
    require(panel["unit"]==UNIT and panel["groups"] in (75,82))
    raw={}
    failed=Counter()
    for p in PATHS:
        for arm in ARMS:
            kept=panel["credit"][arm][str(p)]
            offered=panel["offered"][arm][str(p)]
            past=histories[f"{p}-{arm}"]
            require(len(kept)==len(offered)==len(past)==5)
            for g in range(2,6):
                log=past[g-1]
                act=log["action"]
                delta=[new-old for new,old in zip(offered[g-1],kept[g-2],strict=True)]
                require(len(delta)==panel["groups"] and all(type(z) is int for z in delta))
                require(len(log["scores"])==3 and
                        all(len(x["after"])==len(x["before"])==16 for x in log["scores"]))
                gains=[a-b for x in log["scores"] for a,b in zip(x["after"],x["before"],strict=True)]
                h=4*sum(gains)
                if act=="failed":
                    failed[g]+=1
                    require(not any(delta) and not any(gains))
                    act="R"
                require(act in "ARW" and kept[g-1]==(offered[g-1] if act=="A" else kept[g-2]))
                obs=[]
                for j in range(0,len(delta)-5,6):
                    a,b,c=(delta[j+i]+delta[j+i+1] for i in (0,2,4))
                    obs.append((h,a,b,c,act))
                raw[p,arm,g]=obs
    return raw,dict(failed)


def solve(rows):
    """Exact OLS sign via integer cross-products, rational elimination, positive rescaling.

    X columns enter as 1,H,A[,B] instead of 1,H/48,A/2[,B/2]. Similarly
    target values enter doubled. Neither transformation changes any sign.
    """
    data=list(rows)
    d=len(data[0])-1
    cols=list(zip(*data,strict=True))
    matrix=[[Q(sum(x*y for x,y in zip(cols[i],cols[j],strict=True)))
             for j in range(d+1)] for i in range(d)]
    for j in range(d):
        if not matrix[j][j]:
            raise ArithmeticError("Singular OLS fit")
        pivot=matrix[j][j]
        matrix[j]=[v/pivot for v in matrix[j]]
        for i in range(d):
            if i!=j and matrix[i][j]:
                factor=matrix[i][j]
                matrix[i]=[x-factor*y for x,y in zip(matrix[i],matrix[j],strict=True)]
    beta=[r[-1] for r in matrix]
    scale=lcm(*(v.denominator for v in beta))
    return tuple(int(scale*b) for b in beta)


def yes(beta,h,a,b):
    return sum(x*y for x,y in zip(beta,(1,h,a,b)))>0


def fitted(bank):
    def examples(paths, end, variant):
        require(len(paths) in (9,11) and paths==tuple(sorted(set(paths))))
        for idx,p in enumerate(paths):
            q=paths[(idx+1)%len(paths)]
            for g in range(2,end+1):
                for arm in ARMS:
                    source=q if variant=="rotated" else p
                    for own,other in zip(bank[p,arm,g],bank[source,arm,g],strict=True):
                        yield p,q,own[0],own[1],other[2],other[3]

    @lru_cache(None)
    def cont(paths,end,variant):
        return solve((1,h,c) if variant=="historical" else (1,h,a,b,c)
                     for p,q,h,a,b,c in examples(paths,end,variant))

    def fit(test_path,end,variant):
        paths=tuple(p for p in PATHS if p!=test_path)
        inner={}
        utility=[]
        for p,q,h,a,b,c in examples(paths,end,variant):
            if p not in inner:
                eligible=tuple(x for x in paths if x not in (p,q))
                require(len(eligible)==9 and test_path not in eligible)
                inner[p]=cont(eligible,end,variant)
            realized=b+(c if yes(inner[p],h,a,b) else 0)
            utility.append((1,h,realized) if variant=="historical" else (1,h,a,realized))
        return solve(utility),cont(paths,end,variant)
    return fit


def decide(rule,beta,h,a,b,action):
    if rule=="gate":
        trial,retain=a>0,a+b>0
    elif rule=="pooled":
        trial,retain=h+a>0,h+a+b>0
    elif rule=="retain":
        trial,retain=True,True
    elif rule=="refuse":
        trial,retain=False,False
    elif rule=="H":
        trial,retain=h>0,h>0
    elif rule=="development":
        return action,None
    else:
        trial,retain=yes(beta[0],h,a,0),yes(beta[1],h,a,b)
    return ("R" if not trial else ("A" if retain else "W")),retain


def evaluate(bank,fit,rule,end=None):
    rows={}
    branches={k:Counter() for k in "RAW"}
    for p in PATHS:
        beta=fit(p,end,rule) if rule in MODELS else None
        for arm in ARMS:
            for j,(h,a,b,c,action) in enumerate(bank[p,arm,5]):
                chosen,after=decide(rule,beta,h,a,b,action)
                utility={"A":b+c,"W":b,"R":0}[chosen]
                loss=max(0,b,b+c)-utility
                r=branches[chosen]
                r["n"]+=1
                r["terminal_error"]+=int(c<0 if chosen=="A" else c>0)
                r["terminal_tie"]+=int(c==0)
                r["positive_regret"]+=int(loss>0)
                r["strict_terminal_correct"]+=int(
                    (c>0 and chosen=="A") or (c<0 and chosen!="A"))
                if chosen=="R" and after is not None:
                    reject_gain=-b-(c if after else 0)
                else:
                    reject_gain=0
                rows[p,arm,j]=(chosen,loss,c,reject_gain)
    return rows,branches


def effects(rows,keys):
    n=len(keys)
    m=PER_OFFER*n
    loss=stop=reject=keep=0
    by_group=defaultdict(Counter)
    for k in keys:
        action,regret,c,r=rows[k]
        loss+=regret
        reject+=r
        if action!="R":
            block=by_group[k[2]]
            block["admit"]+=1
            block["total"]+=c
            if action=="W":
                block["withdraw"]+=1
                stop-=c
            else:
                keep+=c
    # Expected value under a uniform fixed-count draw from the admitted
    # offers in the same six-group set, conditional on these admissions.
    matched=stop+sum(Q(x["withdraw"]*x["total"],x["admit"]) for x in by_group.values())
    return {"regret":loss/m,"withdraw":stop/m,"continue":keep/m,
            "matched":float(matched/m),"refusal":reject/m}


def inspect(target,training):
    bank,failed=target
    fit=fitted(training[0])
    rows,stats={},{}
    order=[(rule,None) for rule in STATIC]+[(rule,g) for g in (2,3,4) for rule in MODELS]
    for name,g in order:
        k=name+(str(g) if g else "")
        rows[k],branches=evaluate(bank,fit,name,g)
        stats[k]=dict(effects(rows[k],list(rows[k])), branches=branches)
        if name=="development":
            stats[k]["refusal"]=None
    for k in stats:
        for benchmark in ("retain","H","pooled"):
            stats[k]["vs_"+benchmark]=stats[benchmark]["regret"]-stats[k]["regret"]
    advantages=[stats[f"rotated{i}"]["regret"]-stats[f"learned{i}"]["regret"] for i in (2,3,4)]
    allkeys=list(rows["learned4"])

    def contrasts(keys):
        cur=effects(rows["learned4"],keys)
        savings={name:sum(rows[name][k][1]-rows["learned4"][k][1] for k in keys)/
                 (len(keys)*PER_OFFER) for name in ("retain","H","pooled","rotated4","historical4","gate","development")}
        return dict(savings,**{k:cur[k] for k in ("withdraw","matched","refusal")})

    full=contrasts(allkeys)
    omit={}
    for i,unit in ((0,"path"),(2,"set")):
        comparisons=[contrasts([k for k in allkeys if k[i]!=t]) for t in sorted({k[i] for k in allkeys})]
        omit[unit]={k:[min(x[k] for x in comparisons),max(x[k] for x in comparisons)] for k in full}
    checks={k:full[k]>0 and min(omit["path"][k][0],omit["set"][k][0])>0
            for k in ("retain","H","pooled","rotated4","withdraw","matched","refusal")}
    checks["G2_to_G3"]=advantages[1]>advantages[0]
    checks["G3_to_G4"]=advantages[2]>advantages[1]
    return dict(offers=len(allkeys),failures=failed,summary=stats,advantages=advantages,
                full=full,omit=omit,criterion=checks,
                actions={k:"".join(v[0] for v in records.values()) for k,records in rows.items()})


def main():
    histories=json.loads((ROOT/"decisions.json").read_bytes())["histories"]
    inputs=[series(y,histories) for y in ("2021","2020")]
    return {year:inspect(inputs[i],inputs[1-i]) for i,year in enumerate(("2021","2020"))}


if __name__=="__main__":
    print(json.dumps(main(),sort_keys=True,indent=2))
