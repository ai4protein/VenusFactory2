"""Paired inference for three crossed approving and proposing lineages."""
from collections import Counter, defaultdict
from random import Random
from gate import ACTIONS,BASELINES,events,need,parse

LABELS=("g0","g1_linked","g1_rotated","g2_linked","g2_rotated","g3_linked","g3_rotated")
COMPARISONS=("g3_vs_g0","g3_vs_rotated","g1_step","g2_step","g3_step","linked_slope","rotated_slope",
             "rotated_g1_step","rotated_g2_step","rotated_g3_step")+tuple("g3_vs_"+k for k in BASELINES)
MAX_PER_JOURNAL=3*3*2*4


def performance(rows,rules):
    n=len(rows)
    need(len(rules)==3 and n>0)
    detail=Counter()
    matrix=[]
    forced=[]
    for line in rules:
        cells=[[0]*3 for _ in range(n)]
        shadow=[[0]*3 for _ in range(n)]
        for j,k,_,step,selected,action,why,points,gap in events(rows,line):
            if step==2:
                shadow[j][k]+=points
            else:
                cells[j][k]+=points
            if action is None:
                need(step==1)
                continue
            detail[action,("harm","tie","benefit")[1+(gap>0)-(gap<0)]]+=1
            detail[action,"net"]+=gap
            if why.startswith("tied_"):
                detail[action,"tied_prior"]+=1
        matrix.append(cells)
        forced.append(shadow)
    raw=[[sum(row) for row in line] for line in matrix]
    values=[sum(col) for col in zip(*raw,strict=True)]
    score=sum(values)
    outcomes={}
    for act in ACTIONS:
        counts={k:detail[act,k] for k in ("benefit","harm","tie","net","tied_prior")}
        counts["total"]=sum(counts[k] for k in ("benefit","harm","tie"))
        denominator=outcomes["install"]["total"] if act in ("rollback","retain") else n*18
        counts["opportunities"]=denominator
        counts["rate"]=counts["total"]/denominator if denominator else None
        outcomes[act]=counts
    need(outcomes["install"]["total"]+outcomes["reject"]["total"]==n*18)
    need(outcomes["rollback"]["total"]+outcomes["retain"]["total"]==outcomes["install"]["total"])
    need(outcomes["forced_keep"]["total"]+outcomes["forced_back"]["total"]==n*18)
    byline=list(map(sum,raw))
    bypair=[sum(row[k] for line in matrix for row in line) for k in range(3)]
    need(sum(byline)==sum(bypair)==score)
    return values,dict(raw=score,per100=score*100/(MAX_PER_JOURNAL*n),byline=byline,bypair=bypair,
                       forced=sum(sum(row) for line in forced for row in line),actions=outcomes)


def deltas(v):
    g0,a,b,c,d,e,f,*controls=v
    need(len(controls)==len(BASELINES))
    return (e-g0,e-f,a-g0,c-a,e-c,(-3*g0-a+c+3*e),(-3*g0-b+d+3*f),b-g0,d-b,f-d)+tuple(
        e-v for v in controls)


def inference(inputs,groups,draws=20000):
    n=len(groups)
    need(n>0 and n==len(inputs) and draws>=100)
    bycluster=defaultdict(list)
    changes=[deltas(v) for v in inputs]
    for k,v in zip(groups,changes,strict=True):
        bycluster[k].append(v)
    bundles=[(len(batch),tuple(map(sum,zip(*batch)))) for batch in bycluster.values()]
    sampled=[[] for _ in COMPARISONS]
    m=len(bundles)
    if m>1:
        rng=Random(70913)
        for _ in range(draws):
            selected=[bundles[rng.randrange(m)] for _ in range(m)]
            total=sum(size for size,_ in selected)
            for sim,vals in zip(sampled,zip(*(delta for _,delta in selected)),strict=True):
                sim.append(sum(vals)/total)
    output={}
    for k,obs,values in zip(COMPARISONS,zip(*changes),sampled,strict=True):
        factor=100/(MAX_PER_JOURNAL*(10 if k.endswith("slope") else 1))
        values.sort()
        interval=None if m<2 else [factor*values[(draws-1)//40],factor*values[draws-1-draws//40]]
        output[k]=dict(per100=factor*sum(obs)/n,ci=interval,
                       wins=sum(x>0 for x in obs),losses=sum(x<0 for x in obs),ties=obs.count(0))
    return output


def leave_out(tables,n):
    result={}
    full=tables["g3_linked"]
    for key in ("g0","g3_rotated"):
        control=tables[key]
        delta=full["raw"]-control["raw"]
        result[key]={dimension:[100*(delta-x+y)/(48*n) for x,y in
                                 zip(full[dimension],control[dimension],strict=True)]
                     for dimension in ("byline","bypair")}
    return result


def report(rows,components,trajectories,valid,draws=20000):
    need(len(trajectories)==3 and len(rows)==len(components))
    if not rows:
        return None
    n=len(rows)
    sizes=Counter(components)
    outcomes={}
    tables={}
    for k in LABELS:
        outcomes[k],tables[k]=performance(rows,[line[k] for line in trajectories])
    for k,v in BASELINES.items():
        outcomes[k],tables[k]=performance(rows,[v]*3)
    need(tables["always"]["raw"]==tables["never"]["raw"])
    # Repeating the same physical score under two orientations cannot create credit.
    inputs=list(zip(*(outcomes[k] for k in LABELS+tuple(BASELINES)),strict=True))
    effects=inference(inputs,components,draws)
    check=(valid==[0,1,2] and len(sizes)>=25 and max(sizes.values())*5<=n
           and all(effects[k]["ci"][0]>0 for k in COMPARISONS[:2]))
    return dict(journals=n,components=len(sizes),largest=max(sizes.values()),joint=check,
                raw_denominator=n*MAX_PER_JOURNAL,tables=tables,contrasts=effects,leave_out=leave_out(tables,n))
