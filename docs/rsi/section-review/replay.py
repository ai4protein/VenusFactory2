"""Journal-paired, descriptive review replay on anonymous window-level outcomes."""
from collections import Counter
from itertools import combinations
from math import isfinite
from pathlib import Path
import json
import random
import sys

from catalogue import need, wire, sha
from pilot import MODELS, PLAN

ENGINE = "72d6205eb94097cc8922623836abe152cc2704f6db38305612038e7c7747b00f"
PAIRS = ((1,2),(0,1),(0,2))
RULES = ("stay","switch","direct","proxy")
STATES = (("reject","install"),("rollback","retain"))
PERIODS = ((1,), (2,), (3,), (2,3), (1,2,3))


def integer(x,lo=0,hi=2):
    need(type(x) is int and lo<=x<=hi)


def validate(window):
    need(set(window)=={"positive","by_method","disagree"})
    yes,vals,ds=window["positive"],window["by_method"],window["disagree"]
    integer(yes)
    need(len(vals)==4 and len(ds)==6)
    for hit,empty,idle,loss in vals:
        integer(hit,0,yes)
        integer(empty,0,2-yes)
        integer(idle,empty,empty+yes-hit)
        need(type(loss) in (float,int) and isfinite(loss) and 0<=loss<=2)
    need(vals[-1][:3]==[0,2-yes,2] and vals[-1][3]<=yes)
    for (i,j),d in zip(combinations(range(4),2),ds,strict=True):
        integer(d)
        need(d>=abs(vals[i][0]-vals[j][0])+abs(vals[i][1]-vals[j][1]))
        need(d>=abs(vals[i][2]-vals[j][2]))
        if j==3:
            need(d==2-vals[i][2])


def verified(pin):
    need(len(pin)==64 and all(s in "0123456789abcdef" for s in pin))
    raw=Path("panels-"+pin[:12]+".json").read_bytes()
    need(sha(raw)==pin)
    obj=json.loads(raw)
    need(set(obj)=={"coverage","models","values"} and obj["models"]==list(MODELS))
    ref=obj["coverage"]
    need(len(ref)==64 and set(ref)<=set("0123456789abcdef"))
    cover=Path("coverage-"+ref[:12]+".json").read_bytes()
    need(sha(cover)==ref)
    meta=json.loads(cover)
    need(meta["code"]==ENGINE and meta["plan"]==PLAN)
    need(sha(Path("pilot.py").read_bytes())==ENGINE and sha(Path("PILOT.md").read_bytes())==PLAN)
    counts=meta["counts"]
    rows=obj["values"]
    need(counts["eligible"] is True and len(rows)==counts["status"]["used"]>=64)
    need(sum(counts["months"])==sum(counts["records"].values())==counts["total"])
    need(counts["journals"]==sum(counts["status"].values()))
    for journal in rows:
        need(len(journal)==4)
        for window in journal:
            validate(window)
    return rows


def utility(col):
    return col[0]+col[1]


def pick(observed,current,rule):
    need(len(observed)==2 and current in (0,1) and rule in RULES)
    if rule in RULES[:2]:
        return int(rule=="switch")
    scores=[utility(v) if rule=="direct" else -v[3] for v in observed]
    if scores[0]==scores[1]:
        return current
    return int(scores[1]>scores[0])


def path(panels,rule,forced=False):
    need(len(panels)==4)
    current=int(forced)
    trace=[]
    for t in ((2,) if forced else (1,2,3)):
        selected=pick(panels[t-1],current,rule)
        future=panels[t]
        count=utility(future[selected])
        gap=count-utility(future[1-selected])
        trace.append((t,STATES[current][selected],count,gap,selected))
        current=selected
    return trace


def methods(rows):
    windows=[v for group in rows for v in group]
    n=2*len(windows)
    yes=sum(v["positive"] for v in windows)
    mixed=sum(0<sum(w["positive"] for w in group)<8 for group in rows)
    ans={}
    for i,m in enumerate(MODELS):
        h,e,a,l=[sum(v["by_method"][i][j] for v in windows) for j in range(4)]
        ans[str(m)]=dict(hit=h,empty=e,abstention=a,accuracy=(h+e)/n,
                         nonempty_rate=h/yes if yes else None,empty_rate=e/(n-yes) if n>yes else None,
                         mean_brier=l/n)
    return dict(journals=len(rows),both=mixed,papers=n,positive=yes,empty=n-yes,choices=ans)


def decision_summary(counter):
    return {action:{k:counter[action,k] for k in ("benefit","harm","tie")}
            for action in ("install","reject","rollback","retain")}


def review(journal,pair,rule,forced=False):
    # The two orientations are a matched design within one journal.
    totals=[0]*4
    actions=Counter()
    for a,b in (pair,pair[::-1]):
        inputs=[(r["by_method"][a],r["by_method"][b]) for r in journal]
        for t,action,hits,gap,_ in path(inputs,rule,forced):
            actions[action,("benefit" if gap>0 else "harm" if gap<0 else "tie")]+=1
            totals[t]+=hits
    return totals,actions


def intervals(contrasts,draws=10000):
    # Same resampled journal indices for all time points and both orientations.
    n=len(contrasts)
    need(n>0 and draws>=100 and all(len(v)==4 for v in contrasts))
    rng=random.Random(12027)
    samples=[[] for _ in PERIODS]
    for _ in range(draws):
        a=b=c=0
        for _ in range(n):
            _,x,y,z=contrasts[rng.randrange(n)]
            a+=x
            b+=y
            c+=z
        for column,value in zip(samples,(a,b,c,b+c,a+b+c),strict=True):
            column.append(value)
    result={}
    for ts,values in zip(PERIODS,samples,strict=True):
        values.sort()
        scale=100/(4*len(ts)*n)
        observed=sum(sum(v[t] for t in ts) for v in contrasts)
        result["".join(str(t) for t in ts)]=dict(
            per100=observed*scale,lo=values[(draws-1)*25//1000]*scale,
            hi=values[(draws*975+999)//1000-1]*scale)
    return result


def describe(rows,pair,draws=10000):
    n=len(rows)
    idx=list(combinations(range(4),2)).index(pair)
    counters={k:Counter() for k in RULES}
    shared={k:Counter() for k in RULES[2:]}
    wins=Counter()
    outcomes={k:[] for k in RULES}
    fixed=[0,0]
    oracle=journal_oracle=disagreements=0
    for journal in rows:
        windows=journal[1:]
        counts=[[utility(w["by_method"][j]) for j in pair] for w in windows]
        diffs=[u-v for u,v in counts]
        wins["first"]+=int(max(diffs)>0)
        wins["second"]+=int(min(diffs)<0)
        wins["both"]+=int(min(diffs)<0<max(diffs))
        disagreements+=sum(w["disagree"][idx] for w in windows)
        journal_totals=[sum(col) for col in zip(*counts)]
        journal_oracle+=max(journal_totals)
        for i,s in enumerate(journal_totals):
            fixed[i]+=s
        oracle+=sum(max(v) for v in counts)
        strict=False
        for rule in RULES:
            totals,actions=review(journal,pair,rule)
            counters[rule].update(actions)
            outcomes[rule].append(totals)
            if rule in shared:
                strict|=any(actions["rollback",tag]>0 for tag in ("benefit","harm"))
                shared[rule].update(review(journal,pair,rule,True)[1])
        wins["strict_rollback"]+=int(strict)
    need(max(fixed)<=journal_oracle<=oracle<=6*n)
    need(outcomes["stay"]==outcomes["switch"])
    need(all(sum(x.values())==6*n for x in counters.values()))
    need(all(sum(x.values())==2*n for x in shared.values()))
    eligible=(min(wins["first"],wins["second"])>=20 and wins["both"]>=12 and
              wins["strict_rollback"]>=12)
    diffs=[[x-y for x,y in zip(a,b,strict=True)]
           for a,b in zip(outcomes["direct"],outcomes["proxy"],strict=True)]
    totals={k:[sum(v[t] for v in mat)/2 for t in (1,2,3)] for k,mat in outcomes.items()}
    need(all(sum(v)<=oracle for v in totals.values()))
    return dict(pair=[MODELS[x] for x in pair],scheduled=6*n,disagreements=disagreements,
                journals=dict(wins),support=eligible,fixed=fixed,oracle=oracle,
                journal_fixed_oracle=journal_oracle,success_by_window=totals,
                actions={k:decision_summary(v) for k,v in counters.items()},
                forced={k:decision_summary(v) for k,v in shared.items()},
                direct_minus_proxy=intervals(diffs,draws))


def summarize(pin):
    rows=verified(pin)
    comparisons=[describe(rows,p) for p in PAIRS]
    return dict(input=pin,engine=sha(Path(__file__).read_bytes()),methods=methods(rows),
                comparisons=comparisons,development_support=comparisons[0]["support"])


def main(pin):
    result=summarize(pin)
    body=wire(result)
    key=sha(body)
    path=Path("review-"+key[:12]+".json")
    if path.exists():
        need(path.read_bytes()==body)
    else:
        with path.open("xb") as s:
            s.write(body)
    print(key)
    print(result["methods"])
    for r in result["comparisons"]:
        print({k:v for k,v in r.items() if k not in ("actions","forced")})
    r=result["comparisons"][0]
    print(r["actions"])
    print(r["forced"])


if __name__=="__main__":
    main(sys.argv[1])
