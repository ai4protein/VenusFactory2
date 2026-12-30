"""Repeat the crossed bootstrap by direct sampling of integer cells, without weight matrices."""
import re
import sys

import numpy as np

import readback as r
from independent_paths import TOPICS, require
from independent_tables import SCALE

TRIALS=50000
INDICES=(73,1250,48749)
LABELS=("writers","support","journals","writers_journals","all")
SEEDS=(231201,231202,231203,231204,231205)
BATCH=17


def sample(n,rows,seed):
    gen=np.random.Generator(np.random.PCG64(seed))
    return gen.integers(low=0,high=n,size=(rows,n),dtype=np.int64)


def direct(group,w,u,v):
    """Shape is writer block by history by journal by contrast, all signed."""
    width=group.shape[-1]
    marginal=group.sum(axis=(1,2))[w].sum(axis=1)
    histories=group.sum(axis=(0,2))[u].sum(axis=1)
    journals=group.sum(axis=(0,1))[v].sum(axis=1)
    pair=group.sum(axis=1)[w[:,:,None],v[:,None,:]].reshape(len(w),-1,width).sum(axis=1)
    cells=group[w[:,:,None,None],u[:,None,:,None],v[:,None,None,:]]
    return np.stack([marginal,histories,journals,pair,cells.reshape(len(w),-1,width).sum(axis=1)])


def totals(a,b,rows=TRIALS):
    # Generate a complete index table per dimension before any block of sums.
    require(1<=rows<=TRIALS)
    data=[np.ascontiguousarray(x.transpose(1,2,3,0)) for x in (a,b)]
    sizes=[]
    for z in data:
        k,h,j,n=z.shape
        require(k==12 and 2<=h<=64 and 2<=j<=171 and n==34 and z.dtype==np.int64)
        require(int(z.min())>=-4*SCALE and int(z.max())<=4*SCALE)
        sizes.append(h*j)
    denom=2*SCALE*12*sizes[0]*sizes[1]
    require(4*denom<2**63)
    draw=sample(12,rows,SEEDS[0])
    values=np.zeros((5,rows,34),dtype=np.int64)
    for i,z in enumerate(data):
        u=sample(z.shape[1],rows,SEEDS[1+i])
        v=sample(z.shape[2],rows,SEEDS[3+i])
        for start in range(0,rows,BATCH):
            selected=slice(start,start+BATCH)
            values[:,selected,:]+=sizes[1-i]*direct(z,draw[selected],u[selected],v[selected])
    return values,denom


def limits(raw):
    require(raw.shape==(5,TRIALS,34) and raw.dtype==np.int64)
    raw.sort(axis=1)
    return raw[:,list(INDICES),:]


def verify(result,paired):
    require(result["indices"]==list(INDICES) and result["draws"]==TRIALS and result["seeds"]==list(SEEDS))
    require(result["strata"]==list(TOPICS) and paired["units"]==SCALE)
    data=[np.asarray(paired["values"][g]) for g in TOPICS]
    require([list(x.shape) for x in data]==[result["shapes"][g] for g in TOPICS])
    require([x["contrast"] for x in result["contrasts"]]==paired["keys"] and len(paired["keys"])==34)
    raw,den=totals(*data)
    require(den==result["denominator"])
    slices=limits(raw)
    for i,summary in enumerate(result["contrasts"]):
        band=summary["interval_units"]
        require(set(band)==set(LABELS))
        for j,label in enumerate(LABELS):
            require(band[label]==slices[j,:,i].tolist(),summary["contrast"]+" "+label)
    return slices.size


def main(mode,pin):
    require(mode in r.COMMANDS and re.fullmatch("[a-f0-9]{64}",pin))
    require((mode=="simulated")==((r.ROOT.parents[2]/"SIMULATION.txt").is_file()))
    receipt=r.obj(r.ROOT/"transfer.lock",pin)
    def get(name):
        return r.obj(r.ROOT/name,receipt["outputs"][name])
    result,paired=get("estimates.json"),get("paired.json")
    require(all(list((34,12,*r.SIZES[g]))==result["shapes"][g] for g in TOPICS))
    print(mode,"exact bounds",verify(result,paired),"draws",TRIALS)


if __name__=="__main__":
    require(len(sys.argv)==3)
    main(*sys.argv[1:])
