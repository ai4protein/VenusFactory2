"""Check each expression, generation alias and interval by explicit replicated indexing."""
import math

import numpy as np

from editions import need


def history(block, arm, g):
    actual = arm
    if g == 1:
        actual = "shared"
    elif arm == "swapped" and g <= 3:
        actual = "paired"
    return "edition33-%02d-%s-%d" % (block,actual,g)


def measures(group, b):
    """A separate expansion of the planned contrasts, in millionths times ten."""
    def value(k,g=5,arm="paired"):
        return group[history(b,arm,g)][k]
    fixed = group["fixed"]
    result = {}
    for k in ("A","D","J"):
        sign = 1 if k == "A" else -1
        scores = [value(k,g)*sign for g in range(1,6)]
        for i in range(1,5):
            result[f"{k}.G{i+1}-G{i}"] = scores[i]-scores[i-1]
        for arm in ("withheld","displaced"):
            result[f"{k}.vs-{arm}"] = scores[-1]-sign*value(k,5,arm)
        result[k+".G5-G1"] = scores[-1]-scores[0]
        result[k+".G5-G3"] = scores[-1]-scores[2]
    result["A.G5"] = value("C")-value("D")
    result["J.vs-prefix"] = fixed["prefix"]-value("J")
    for k in ("C","E"):
        for i in (3,4,5):
            result[f"{k}.G{i}-G{i-1}"] = value(k,i-1)-value(k,i)
        for g in (1,3):
            result[f"{k}.G5-G{g}"] = value(k,g)-value(k)
    for k in ("fast","slow","pooled","position","local","average","rich","basic","persistence"):
        result["D.vs-"+k] = fixed[k]-value("D")
        result["E.vs-"+k] = fixed[k]-value("E")
    for k in ("keep","back","install"):
        result["J.vs-"+k] = fixed[k]-value("J")
    for k in ("D","P","F","M","N","U","H"):
        parent = "J" if k in ("M","H") else "E"
        result[parent+".vs-"+k] = value(k)-value(parent)
        if k in "MNUH":
            result[k+".G5-G1"] = value(k,1)-value(k)
    for branch in ("withheld","displaced"):
        result["E.vs-"+branch] = value("E",5,branch)-value("E")
    for g in (4,5):
        for k in ("D","J","A","E","C"):
            direction = -1 if k == "A" else 1
            alternative = value(k,g,"swapped")
            result[f"swapped.{k}.G{g}-G3"] = direction*(value(k,3)-alternative)
            if k != "C":
                result[f"order.{k}.G{g}"] = direction*(alternative-value(k,g))
    for name in ("miss_install","harm_install","miss_return","harm_return","wrong_keep"):
        result[name+".rate"] = (value("J_"+name,1)-value("J_"+name))*10**6
        result[name+".cost"] = value("J_cost_"+name,1)-value("J_cost_"+name)
    out = {k:v*10 for k,v in result.items()}
    for k in ("A","D","J"):
        out[k+".slope"] = (2*result[k+".G5-G1"]+result[k+".G4-G3"]+result[k+".G3-G2"])
    gap = value("J35")-value("J53")
    out["J.G5-G3.choice"] = 5*(result["J.G5-G3"]+gap)
    out["J.G5-G3.credit"] = 5*(result["J.G5-G3"]-gap)
    return out


def table(parts,keys):
    values = []
    for b in range(12):
        row = []
        for sample in parts:
            scores = measures(sample,b)
            need(set(scores) == set(keys))
            row.append([scores[k] for k in keys])
        values.append(row)
    return np.asarray(values,dtype=np.int64)


def direct(cube,sizes,draws,dependent):
    """Take the sampled rows and columns literally, with duplicates, in small chunks."""
    random = np.random.Generator(np.random.PCG64(331701+int(dependent)))
    ids = random.integers(12,size=(draws,12),dtype=np.int64)
    times = random.integers(22,size=(draws,8 if dependent else 22),dtype=np.int64)
    if dependent:
        times = np.column_stack([(times[:,j//3]+j%3)%22 for j in range(22)])
    out = np.empty((draws,cube.shape[2]))
    for i in range(0,draws,80):
        pick = times[i:i+80]
        first = cube[ids[i:i+80]].sum(axis=1)
        sums = first[np.arange(len(pick))[:,None],pick].sum(axis=1)
        output = sizes[pick].sum(axis=1)*12*10**7
        out[i:i+80] = sums/output[:,None]
    return out


def limits(numbers, high):
    n = len(numbers)
    ordered = np.sort(numbers)
    denominator = 80 if high else 40
    def boundary(a):
        j,r = divmod((n-1)*a,denominator)
        return (ordered[j]*(denominator-r)+ordered[min(n-1,j+1)]*r)/denominator
    return float(boundary(1)),float(boundary(denominator-1))


def agree(a,b):
    return math.isclose(a,b,rel_tol=0,abs_tol=1e-13)


def planned(name):
    if name in {"order.J.G4","order.J.G5"}:
        return "order","difference"
    if name in {"J.vs-M","J.vs-H"}:
        return "credit","margin"
    if name in {"A.G5","C.G5-G1"}:
        return "learning","positive" if name.startswith("A") else "preserve"
    method,kind = name.split(".",1)
    if method in ("J","D","A"):
        group = "decisions" if method=="J" else "learning"
        if kind in ("G5-G1","vs-displaced","vs-withheld") or name == "J.vs-prefix":
            return group,"margin"
        if kind in ("slope","G5-G3"):
            return group,"positive"
        if kind in {f"G{j+1}-G{j}" for j in range(1,5)}:
            return group,"preserve"
    if method == "E" and (kind in ("G5-G1","G5-G3") or
                           (kind.startswith("vs-") and kind not in ("vs-N","vs-U"))):
        return "procedure","margin"
    if name in ("J.G5-G3.credit","J.G5-G3.choice"):
        return "mechanism","describe"
    return "description","describe"


def verify(data,main,changes,*,draws=50000):
    stages = [data[str(i)] for i in range(22)]
    sizes = np.array([k["fixed"]["n"] for k in stages],dtype=np.int64)
    need(sum(sizes) == 230)
    keys = sorted(main)
    need(len(keys) == 103)
    cube = table(stages,keys)
    distribution = direct(cube,sizes,draws,False)
    all_weight = 230*12*10**7
    subsets = []
    for j,name in enumerate(keys):
        value = main[name]
        x = int(cube[:,:,j].sum())
        need(value["numerator"]*all_weight == value["denominator"]*x)
        need(agree(value["point"],x/all_weight))
        need(value["positive_blocks"] == sum(cube[:,:,j].sum(axis=1)>0))
        family,test = planned(name)
        need((value["family"],value["test"]) == (family,test))
        high = family=="order"
        need(value["confidence"] == (97.5 if high else 95))
        lower,upper = limits(distribution[:,j],high)
        need(agree(lower,value["interval"][0]) and agree(upper,value["interval"][1]))
        checks = {"difference":abs(x)*500 >= all_weight and (upper<0 or lower>0),
                  "margin":x*500 >= all_weight and lower>0,"positive":lower>0,
                  "preserve":lower> -1/500,"describe":None}
        need(checks[test] == value["passed"])
        if name.startswith("order.") or (name.split(".",1)[0] in ("A","C","D","J","E")
                                           and name.split(".",1)[1] in ("G5-G1","G5-G3")):
            subsets.append(j)
    del distribution
    need({keys[j] for j in subsets} == set(changes))
    nearby = direct(cube[:,:,subsets],sizes,draws,True)
    subset = table([data["reduced"]],keys)
    m = data["reduced"]["fixed"]["n"]
    for k,j in enumerate(subsets):
        label = keys[j]
        output = changes[label]
        values = cube[:,:,j]
        need(output["retained"] == m and len(output["blocks"]) == 12 and len(output["months"]) == 22)
        for t in range(12):
            without = int(np.delete(values,t,axis=0).sum())
            need(agree(output["blocks"][t],without/(230*11*10**7)))
        for t in range(22):
            without = int(np.delete(values,t,axis=1).sum())
            need(agree(output["months"][t],without/((230-int(sizes[t]))*12*10**7)))
        if m:
            need(agree(output["subset"],subset[:,:,j].sum()/(m*12*10**7)))
        else:
            need(output["subset"] is None)
        lo,hi = limits(nearby[:,k],label in {"order.J.G4","order.J.G5"})
        need(agree(lo,output["circular"][0]) and agree(hi,output["circular"][1]))
    return dict(contrasts=len(keys),sensitivity=len(subsets),draws=draws)
