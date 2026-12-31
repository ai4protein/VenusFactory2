"""Pre-outcome limits using the fact that histories are crossed with the same journals."""
from fractions import Fraction as F
from math import gcd
import sys

import numpy as np
import numpy.random

import catalogue
import crossed as c
import policy_flow as f
from catalogue import HERE, need, new, pack, read, sha

GROUPS=f.GROUPS
TRIALS=50000
GROUP_WIDTH=34
WRITERS=12
LABELS=c.NAMES
ONE=12*27720
SPAN=ONE-27720
UNIT=ONE*30
STEPS=5
RULES=f.m.contrasts.design()
ROWS={label:i for i,label in enumerate(f.m.t.KEYS)}
NAME=HERE/"possibility.json"
REPS=HERE/"coefficients.json"
FILES=("POSSIBILITY.md","possibility.py","test_possibility.py","test_crossed.py","crossed.py",
       "policy_flow.py","method_order.py","ANALYSIS.md","METHOD_ORDER.md")


def normalized(poly):
    """Positive common factors and offsets have no effect on the induced rank."""
    need(poly.field=="rank")
    v={}
    for weight,symbol in poly.terms:
        if symbol:
            v[symbol]=v.get(symbol,0)+int(weight)
    d=gcd(*v.values())
    return tuple((k,a//d) for k,a in sorted(v.items()) if a)


def library(offers,ref):
    functions={normalized(p) for p in ref.fixed}
    functions.update(normalized(x.rank) for chain in offers.values() for x in chain if x is not None)
    return tuple(sorted(functions))


def selected(z):
    action=z[...,8,None]
    return np.take_along_axis(z[...,1:4],action,axis=-1)[...,0]


def tally(block,offers,ref,z,functions):
    """Direct counts for fixed menus and active offers, across all six orderings."""
    n=z.shape[2]
    f.m.verify(z,n)
    k=len(functions)
    locate={name:i for i,name in enumerate(functions)}
    fixed=np.array([locate[normalized(rule)] for rule in ref.fixed])
    ids={a:np.array([locate[normalized(r.rank)] for r in f.m.t.slow.programs(offers[block,a])])
         for a in f.score.ARMS}
    counts=np.zeros((GROUP_WIDTH,n,k),dtype=np.int16)
    known=np.zeros((GROUP_WIDTH,n),dtype=np.int16)
    row=np.arange(n)
    for idx,r in enumerate(RULES):
        for w,arm,label,g in r.terms:
            if label in ("flat","flat_first"):
                mode="aligned" if label=="flat" else "first"
                raw=z[:,ROWS[arm,"judge",g,mode],:,:,5:8]
                ties=((raw==0)|(raw==raw[...,:1])).all(axis=-1)
                known[idx]+=w*ties.sum(axis=(0,2)).astype(np.int16)
            elif label.startswith("judge"):
                mode="aligned" if label=="judge" else label.removeprefix("judge_")
                chosen=selected(z[:,ROWS[arm,"judge",g,mode]])
                need(chosen.min()>=0)
                np.add.at(counts[idx],(np.broadcast_to(row[None,:,None],chosen.shape),fixed[chosen]),w)
            elif label.startswith("native"):
                mode="aligned" if label=="native" else label.removeprefix("native_")
                if g:
                    chosen=selected(z[0,ROWS[arm,"native",5,mode],:,g-1,:])
                    need(chosen.min()>=0)
                    counts[idx,row,ids[arm][chosen]]+=30*w
                else:
                    counts[idx,:,fixed[0]]+=30*w
            else:
                j=f.m.d.FIXED.index(label)
                counts[idx,:,fixed[j]]+=30*w
    need(not np.any(counts.sum(axis=-1)))
    need(np.max(np.abs(known))<=30 and np.max(np.abs(counts))<=120)
    return counts,known


def serialize(groups,functions):
    info={}
    for g,(x,t) in groups.items():
        values=np.argwhere(x)
        compact=[[*map(int,k),int(x[tuple(k)])] for k in values]
        info[g]=dict(shape=list(x.shape),nonzero=compact,known=t.tolist())
    return dict(methods=functions,contrasts=[q.name for q in RULES],
                cells=info,order=["contrast","writer","support","ranker"],unit=UNIT)


def amount(coeffs,fixed):
    """A necessary ceiling on an average over any nonnegative integer cell weights."""
    return np.maximum(0,coeffs).sum(axis=-1,dtype=np.int64)*SPAN+fixed.astype(np.int64)*ONE


def omitted(x,k,axis):
    coef=x.sum(axis=(1,2),dtype=np.int64)
    given=k.sum(axis=(1,2),dtype=np.int64)
    if axis is None:
        return amount(coef,given)
    need(axis in (1,2))
    a=x.sum(axis=3-axis,dtype=np.int64)
    b=k.sum(axis=3-axis,dtype=np.int64)
    return amount(coef[:,None,:]-a,given[:,None]-b)


def prepare(x,known):
    # Within each contrast retain a possible zero column so every reduction has a start.
    n,w,h,k=x.shape
    need((n,w)==(GROUP_WIDTH,WRITERS) and 2<=h<=64)
    need(np.abs(x.astype(np.int64)).max()<=120 and np.abs(known.astype(np.int64)).max()<=30)
    need(k<=162 and not np.any(x.sum(axis=-1)))
    need(known.shape==x.shape[:3] and 120*w*h<2**53)
    retain=x.any(axis=(1,2))
    retain[:,0]=True
    starts=np.cumsum(retain.sum(axis=1))-retain.sum(axis=1)
    m=x.transpose(0,3,1,2)[retain].reshape(-1,w*h)
    return m.astype(np.float64).T.copy(),known.reshape(n,w*h).astype(np.int64).T,starts


def weighted(source,weight):
    m,d,starts=source
    w=weight.reshape(len(weight),-1)
    need(w.dtype==np.int64 and w.min()>=0 and np.all(w.sum(axis=1)==w.shape[1]))
    scaled=w.astype(np.float64)@m
    need(np.abs(scaled).max()<=120*w.shape[1] and np.array_equal(scaled,np.rint(scaled)))
    positives=np.maximum(scaled,0).astype(np.int64)
    summed=np.add.reduceat(positives,starts,axis=1)
    return SPAN*summed+ONE*(w@d)


def observations(groups):
    sizes=[groups[g][0].shape[2] for g in GROUPS]
    h0,h1=sizes
    denom=2*WRITERS*h0*h1*UNIT
    totals=[]
    drop_writers=[]
    drop_histories=[]
    for g in GROUPS:
        x,t=groups[g]
        totals.append(omitted(x,t,None))
        drop_writers.append(omitted(x,t,1))
        drop_histories.append(omitted(x,t,2))
    table=[]
    for k in range(GROUP_WIDTH):
        per=[F(int(totals[i][k]),WRITERS*UNIT*sizes[i]) for i in (0,1)]
        joint=sum(per)/2
        left=[(F(int(u),h0)+F(int(v),h1))/(2*(WRITERS-1)*UNIT)
              for u,v in zip(drop_writers[0][k],drop_writers[1][k],strict=True)]
        histories=[(F(int(x),(sizes[i]-1)*WRITERS*UNIT)+per[1-i])/2
                   for i in (0,1) for x in drop_histories[i][k]]
        table.append((joint,per,[min(left),min(histories),joint]))
    return table,denom


def bounds(groups,draws=TRIALS,chunk=384):
    # Terminal choices share an unknown mean for each method within each topic.
    # Positive and negative occurrences cancel before the maximization.
    sizes=[groups[g][0].shape[2] for g in GROUPS]
    rng=[np.random.Generator(np.random.PCG64(231201+i)) for i in range(3)]
    matrix=[prepare(*groups[g]) for g in GROUPS]
    values=np.zeros((3,draws,GROUP_WIDTH),dtype=np.int64)
    for left in range(0,draws,chunk):
        right=min(draws,left+chunk)
        n=right-left
        w=c.original.weights(rng[0],WRITERS,n)
        for i,h in enumerate(sizes):
            u=c.original.weights(rng[i+1],h,n)
            ways=(np.broadcast_to(w[:,:,None],(n,WRITERS,h)),
                  np.broadcast_to(u[:,None,:],(n,WRITERS,h)),w[:,:,None]*u[:,None,:])
            for j,weight in enumerate(ways):
                values[j,left:right]+=sizes[1-i]*weighted(matrix[i],weight)
    return values


def describe(groups):
    table,den=observations(groups)
    raw=bounds(groups)
    raw.partition(73,axis=1)
    records=[]
    for idx,rule in enumerate(RULES):
        point,topic,omissions=table[idx]
        t=point*den
        need(t.denominator==1)
        a,b,d=map(int,raw[:,73,idx])
        by=dict(zip(LABELS,(a,b,int(t),a,d),strict=True))
        possible=c.criteria(point,topic,omissions,by.values(),rule.minimum)
        zero_cells=[]
        for g in GROUPS:
            x,k=groups[g]
            zero_cells.append(int((~x[idx].any(axis=-1)&(k[idx]==0)).sum()))
        records.append(dict(contrast=rule.name,family=rule.group,minimum=rule.minimum,
                            zero_cells=zero_cells,pooled=c.pair(point),strata=list(map(c.pair,topic)),
                            omission_minima=list(map(c.pair,omissions)),lower_bound_ceiling=by,
                            possible=bool(possible)))
    return dict(order=list(GROUPS),lower_units=den,comparisons=records,
                families={g:all(v["possible"] for v in records if v["family"]==g)
                          for g in sorted({r.group for r in RULES})})


def inputs(plan):
    need(sha(read(HERE/"evaluation.lock"))==plan)
    obj=f.inspect(HERE/"evaluation.lock")
    base=f.check(obj["policy"])
    doc=f.verify_ledger(obj["policy"])
    need(f.inspect(f.VERIFIED)==f.receipt(doc,sha(read(f.LEDGER))))
    need(sha(read(f.VERIFIED))==obj["decisions"])
    offers,ref,_=f.link(obj["writer_archive"])
    functions=library(offers,ref)
    groups={}
    for g in GROUPS:
        counts=[]
        for b in range(WRITERS):
            rec=f.inspect(f.route(g,b))
            z=f.m.decode(rec,g,b,base["histories"][g],obj["policy"])
            counts.append(tally(b,offers,ref,z,functions))
        groups[g]=tuple(np.stack(series,axis=1) for series in zip(*counts,strict=True))
    return groups,functions


def main(args):
    need(len(args)==2)
    act,plan=args
    need(act in ("--record","--verify"))
    build=act=="--record"
    r,_=f.permitted("--check")
    r.extend([HERE/"evaluation.lock",*(HERE/k for k in FILES)])
    w=[REPS,NAME]
    if not build:
        r.extend(w)
        w=[]
    sys.addaudithook(f.guard(r,w))
    if build:
        need(not any(p.exists() for p in (*w,HERE/"endpoint.lock",HERE/"questions_endpoint.json")))
    groups,functions=inputs(plan)
    obj=serialize(groups,functions)
    info=dict(plan=plan,files=catalogue.hashes(FILES),counts=sha(pack(obj)),ceilings=describe(groups))
    if build:
        new(REPS,obj)
        new(NAME,info)
    need(read(REPS)==pack(obj) and read(NAME)==pack(info))
    print("record",sha(read(NAME)),"methods",len(functions),
          "necessary conditions unmet",sum(not v["possible"] for v in info["ceilings"]["comparisons"]))


if __name__=="__main__":
    main(sys.argv[1:])
