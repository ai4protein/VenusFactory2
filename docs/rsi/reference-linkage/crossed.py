"""Paired and crossed uncertainty with equal weight for the two topic strata."""
from fractions import Fraction as F
import math

import numpy as np

from catalogue import need
from method_order import contrasts as original
from placement import GROUPS

NAMES=("writers","support","journals","writers_journals","all")
WIDTH=34
BLOCKS=12
SCALE=6*original.SCALE
SEED=231201
DRAWS=50000
LIMITS=(73,1250,48749)
BATCH=128


def dimensions(arrays):
    need(set(arrays)==set(GROUPS))
    sizes=[]
    for g in GROUPS:
        z=arrays[g]
        need(z.ndim==4 and z.shape[:2]==(WIDTH,BLOCKS) and z.dtype==np.int64)
        h,j=z.shape[2:]
        need(2<=h<=64 and 2<=j<=171 and np.max(np.abs(z))<=4*SCALE)
        need(4*SCALE*BLOCKS*h*j<2**53)
        sizes.append(h*j)
    need(8*SCALE*BLOCKS*math.prod(sizes)<2**63)
    return sizes


def denominator(sizes):
    return SCALE*2*BLOCKS*math.prod(sizes)


def projected(values):
    """Precompute marginal sums. The last two matrices use exact float64 integer products."""
    out=[values.sum(axis=axes) for axes in ((2,3),(1,3),(1,2))]
    for a in (values.sum(axis=2),values):
        out.append(a.reshape(WIDTH,-1).astype(np.float64))
    return out


def multiply(totals,w,u,v):
    joints=[(w[:,:,None]*v[:,None,:]),(w[:,:,None,None]*u[:,None,:,None]*v[:,None,None,:])]
    results=[m@x.T for m,x in zip(totals[:3],(w,u,v),strict=True)]
    for mat,x in zip(totals[3:],joints,strict=True):
        raw=mat@x.reshape(len(w),-1).astype(np.float64).T
        need(np.max(np.abs(raw))<2**53 and np.all(raw==np.rint(raw)))
        results.append(raw.astype(np.int64))
    return np.stack(results)


def resample(arrays,draws=DRAWS,chunk=BATCH):
    sizes=dimensions(arrays)
    rng=[np.random.Generator(np.random.PCG64(SEED+i)) for i in range(5)]
    need(type(draws) is int and type(chunk) is int and 1<=draws<=DRAWS and 1<=chunk<=BATCH)
    bases=[projected(arrays[g]) for g in GROUPS]
    results=np.empty((len(NAMES),WIDTH,draws),dtype=np.int64)
    for start in range(0,draws,chunk):
        end=min(start+chunk,draws)
        n=end-start
        writers=original.weights(rng[0],BLOCKS,n)
        part=np.zeros((len(NAMES),WIDTH,n),dtype=np.int64)
        for i,g in enumerate(GROUPS):
            h,j=arrays[g].shape[2:]
            histories=original.weights(rng[1+i],h,n)
            journals=original.weights(rng[3+i],j,n)
            part+=multiply(bases[i],writers,histories,journals)*sizes[1-i]
        results[:,:,start:end]=part
    return results,denominator(sizes)


def locations(arrays,k):
    need(0<=k<WIDTH)
    a,b=[arrays[g][k] for g in GROUPS]
    means=[]
    for z in (a,b):
        means.append(F(int(z.sum()),z.size*SCALE))
    pooled=sum(means)/2
    block_sum=np.zeros(BLOCKS,dtype=object)
    tests=[[],[],[]]
    for i,z in enumerate((a,b)):
        for axis in range(3):
            totals=z.sum(axis=tuple(k for k in range(3) if k!=axis))
            removed=z.size//len(totals)
            left=(z.size-removed)*SCALE
            for q,v in enumerate(totals):
                reduced=F(int(z.sum()-v),left)
                if axis==0:
                    block_sum[q]+=reduced/2
                else:
                    tests[axis].append((means[1-i]+reduced)/2)
    tests[0]=list(block_sum)
    return pooled,means,[min(v) for v in tests]


def criteria(point,groups,omitted,lower,minimum):
    signs=all(v>0 for v in (*groups,*omitted,*lower))
    return signs and point>0 and point>=F(minimum,1000)


def intervals(replicates):
    need(replicates.shape==(len(NAMES),WIDTH,DRAWS) and replicates.dtype==np.int64)
    replicates.partition(LIMITS,axis=2)
    return replicates[:,:,list(LIMITS)]


def pair(v):
    return [v.numerator,v.denominator]


def summarize(arrays):
    cases=original.design()
    need(len(cases)==WIDTH)
    raw,denom=resample(arrays)
    bounds=intervals(raw)
    output=[]
    for k,c in enumerate(cases):
        point,groups,reduced=locations(arrays,k)
        need((point*denom).denominator==1)
        band={name:[int(v) for v in bounds[i,k]] for i,name in enumerate(NAMES)}
        passed=criteria(point,groups,reduced,bounds[:,k,0],c.minimum)
        output.append(dict(contrast=c.name,family=c.group,minimum=c.minimum,estimate=pair(point),
                           strata=list(map(pair,groups)),minimum_after_omission=list(map(pair,reduced)),
                           interval_units=band,passes=bool(passed)))
    passed={k:all(d["passes"] for d in output if d["family"]==k) for k in sorted({v.group for v in cases})}
    return dict(draws=DRAWS,seeds=list(range(SEED,SEED+5)),indices=list(LIMITS),
                shapes={g:list(arrays[g].shape) for g in GROUPS},strata=list(GROUPS),
                omissions=list(NAMES[:3]),denominator=denom,contrasts=output,all_in_family=passed)
