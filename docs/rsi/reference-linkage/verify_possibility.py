"""Independent post-evaluation agreement between decision counts and all observed contrasts."""
from fractions import Fraction as F
import math
import sys

import readback as r
from independent_paths import TOPICS, ONE, h, grade, require


def decode_rank(spec):
    require(isinstance(spec,list))
    if not spec:
        return "0"
    require(spec==sorted(spec) and len(spec)==len({p[0] for p in spec}))
    require(all(k and type(w) is int and w for k,w in spec))
    require(math.gcd(*(w for k,w in spec))==1)
    return " ".join(str(w)+k for k,w in spec)


def projections(methods,held):
    scores=[]
    for expression in methods:
        formula=decode_rank(expression)
        ranking=[]
        for journal in held:
            terms=[grade(formula,q) for q in journal["held"]]
            ranking.append(sum(27720//rank for rank in terms)*(12//len(terms)))
        scores.append(ranking)
    return scores


def recompute(record,scores,size):
    n,w,hist,k=record["shape"]
    require((n,w,k)==(34,12,len(scores)))
    require(len(record["known"])==n)
    require(all(len(b)==w and all(len(v)==hist for v in b) for b in record["known"]))
    result=[[[[base*ONE]*size for base in entry] for entry in contrast] for contrast in record["known"]]
    shifts={}
    last=None
    for i,j,l,p,v in record["nonzero"]:
        require(0<=i<n and 0<=j<w and 0<=l<hist and 0<=p<k and v and type(v) is int)
        require(last is None or last<(i,j,l,p))
        last=(i,j,l,p)
        shifts[i,j,l]=shifts.get((i,j,l),0)+v
        for q in range(size):
            result[i][j][l][q]+=scores[p][q]*v
    require(not any(shifts.values()))
    return result


def ceiling(info,report):
    bound=info["ceilings"]
    require(bound["order"]==list(TOPICS))
    require(len(bound["comparisons"])==len(report["contrasts"])==34)
    counters=0
    impossible=[]
    for a,b in zip(bound["comparisons"],report["contrasts"],strict=True):
        for field in ("contrast","family","minimum"):
            require(a[field]==b[field])
        require(F(*a["pooled"])>=F(*b["estimate"]))
        counters+=1
        for left,right in (("strata","strata"),("omission_minima","minimum_after_omission")):
            for x,y in zip(a[left],b[right],strict=True):
                require(F(*x)>=F(*y))
                counters+=1
        require(set(a["lower_bound_ceiling"])==set(b["interval_units"]))
        for key,val in a["lower_bound_ceiling"].items():
            require(F(val,bound["lower_units"])>=F(b["interval_units"][key][0],report["denominator"]))
            counters+=1
        positive=all(F(*x)>0 for x in a["strata"]+a["omission_minima"])
        positive &= min(a["lower_bound_ceiling"].values())>0
        positive &= F(*a["pooled"])>=F(a["minimum"],1000)
        require(positive==a["possible"])
        if not positive:
            require(not b["passes"])
            impossible.append(a["contrast"])
    require(counters==374)
    return impossible


def check(mode,limit_pin,table_pin):
    require(mode in r.COMMANDS and (mode=="simulated")==((r.ROOT.parents[2]/"SIMULATION.txt").is_file()))
    receipt=r.obj(r.ROOT/"transfer.lock",table_pin)
    info=r.obj(r.ROOT/"possibility.json",limit_pin)
    require(info["plan"]==receipt["plan"])
    for k in ("possibility.py","POSSIBILITY.md","test_possibility.py","test_crossed.py","crossed.py",
              "policy_flow.py","method_order.py","ANALYSIS.md","METHOD_ORDER.md"):
        require(h(r.checked(r.ROOT/k))==info["files"][k])
    record=r.obj(r.ROOT/"coefficients.json",info["counts"])
    points=r.obj(r.ROOT/"paired.json",receipt["outputs"]["paired.json"])
    report=r.obj(r.ROOT/"estimates.json",receipt["outputs"]["estimates.json"])
    held=r.obj(r.ROOT/"endpoint.lock",receipt["endpoint"])
    reserved=r.obj(r.ROOT/"questions_endpoint.json",held["payload"])
    require(len(record["contrasts"])==34 and record["contrasts"]==points["keys"])
    require(record["unit"]==points["units"]==30*ONE)
    for g in TOPICS:
        ranking=projections(record["methods"],reserved[g])
        expect=recompute(record["cells"][g],ranking,len(reserved[g]))
        require(expect==points["values"][g])
        print("recovered",g,"cells",34*12*len(expect[0][0])*len(reserved[g]))
    failed=ceiling(info,report)
    print(mode,"374 necessary bounds, unattainable",len(failed))


if __name__=="__main__":
    require(len(sys.argv)==4)
    check(*sys.argv[1:])
