"""Development diagnostic for the value of additional evidence on proposal reuse.

Only closed numerical archives are inputs. All score arithmetic after
prediction uses signed integer units, except for the random-withdrawal value.
"""
import json
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent
DOCS=HERE.parent/"lineage-study"
UNIT=1440000
P=tuple(range(12))
ARMS=("adaptive","blind","fixed","mixed")
VARIANTS=("learn","rotate","history")
LABELS="RWA"

def check(ok,msg="consistency failure"):
    if not ok:
        raise ValueError(msg)

def cohort(year):
    data=json.loads((DOCS/f"{year}_rank.json").read_bytes())
    logs=json.loads((DOCS/"decisions.json").read_bytes())["histories"]
    n=data["groups"]//6
    check(data["unit"]==UNIT and n=={2021:13,2020:12}[year])
    # path × generation × arm × document set × (H, A, B, C, disposition, failure)
    matrix=np.zeros((12,4,4,n,6),dtype=np.int64)
    for p in P:
        s=str(p+1)
        for j,arm in enumerate(ARMS):
            path=logs[s+"-"+arm]
            for k,row in enumerate(path[1:]):
                check(row["before"]==path[k]["retained"])
                dif=np.array(data["offered"][arm][s][k+1])-data["credit"][arm][s][k]
                scores=row["scores"]
                dev=np.array([stage["saving"] for stage in scores])
                check(dev.shape==(3,16))
                for stage in scores:
                    check(np.array_equal(stage["saving"],np.subtract(stage["after"],stage["before"])))
                fail=row["error"] is not None
                if fail:
                    check(row["action"]=="failed" and not dev.any() and not dif.any())
                m=matrix[p,k,j]
                m[:,0]=4*dev.sum()
                m[:,1:4]=dif[:6*n].reshape(n,3,2).sum(axis=2)
                m[:,4]=0 if fail else LABELS.index(row["action"])
                m[:,5]=fail
    check(matrix[...,5].sum()==13*n)
    return matrix

def regress(x,y):
    coeff,_,rank,_=np.linalg.lstsq(x,y,rcond=None)
    check(rank==x.shape[1] and np.all(np.isfinite(coeff)),"unidentified prediction")
    return coeff

def design(rows,mode,trial):
    first=[np.ones(len(rows)),rows[:,0]/(48*UNIT)]
    if mode!="history":
        first.append(rows[:,1]/(2*UNIT))
        if trial:
            first.append(rows[:,2]/(2*UNIT))
    return np.column_stack(first)

def assign(data,paths,mode):
    rows=data[list(paths)].copy()
    if mode=="rotate":
        rows[...,2:4]=np.roll(rows[...,2:4],-1,axis=0)
    return rows.reshape(len(paths),-1,6)

def continuation(rows,mode):
    return regress(design(rows,mode,True),rows[:,3]/(2*UNIT))

def fit(matrix,last,excluded,mode):
    check(mode in VARIANTS and excluded in P and last in (2,3,4))
    data=matrix[:,:last-1]
    paths=[p for p in P if p!=excluded]
    grouped=assign(data,paths,mode)
    early=[]
    for i,p in enumerate(paths):
        donor=paths[(i+1)%len(paths)]
        inside=[q for q in paths if q not in (p,donor)]
        check(len(inside)==9)
        training=assign(data,inside,mode).reshape(-1,6)
        coeff=continuation(training,mode)
        held=grouped[i]
        keep=design(held,mode,True)@coeff>0
        early.extend(held[:,2]+keep*held[:,3])
    joined=grouped.reshape(-1,6)
    first=regress(design(joined,mode,False),np.array(early)/(2*UNIT))
    return first,continuation(joined,mode)

def apply(rows,model,mode):
    first,second=model
    take=design(rows,mode,False)@first>0
    keep=design(rows,mode,True)@second>0
    return take,keep

def policy(rows,other):
    h,a,b,_=rows[:,:4].T
    shape=rows.shape[0]
    yes=np.ones(shape,dtype=bool)
    no=~yes
    out=dict(refuse=(no,no),accept=(yes,yes),fixed=(a>0,a+b>0),
             mean=(h>0,h>0),pooled=(h+a>0,h+a+b>0),
             original=(rows[:,4]>0,rows[:,4]==2))
    pars={}
    for mode in VARIANTS:
        for g in range(2,5):
            name=f"{mode}{g}"
            model=[fit(other,g,p,mode) for p in P]
            pars[name]=[[a.tolist(),b.tolist()] for a,b in model]
            parts=np.split(rows,12)
            choices=[apply(r,m,mode) for r,m in zip(parts,model,strict=True)]
            out[name]=tuple(np.concatenate(items) for items in zip(*choices))
    return out,pars

def deletion(d):
    out=[]
    for axis in (0,2):
        x=d.mean(axis=tuple(i for i in range(3) if i!=axis))
        skip=(x.sum()-x)/(len(x)-1)
        out.append([float(min(skip)),float(max(skip))])
    return {"mean":float(d.mean()),"omit_path":out[0],"omit_set":out[1]}

def evaluate(target,other):
    n=target.shape[3]
    blocks=(12,4,n)
    examples=target[:,3].reshape(-1,6)
    b,c=examples[:,2:4].T
    best=np.maximum.reduce([0*b,b,b+c])
    programs,pars=policy(examples,other)
    stats={}
    outcome={}
    for key,(trial,keep) in programs.items():
        r,w,a=~trial,trial&~keep,trial&keep
        payoff=trial*b+a*c
        outcome[key]=payoff.reshape(blocks)
        # Uniform withdrawals within the exact same trial sets. Positive means helpful.
        entrants=trial.reshape(blocks).sum(axis=(0,1))
        dropped=w.reshape(blocks).sum(axis=(0,1))
        total=(trial*c).reshape(blocks).sum(axis=(0,1))
        lottery=float(np.dot(dropped/np.maximum(entrants,1),total))
        unit=4*UNIT*len(c)
        actual=-int(c[w].sum())
        stats[key]=dict(regret=int((best-payoff).sum())/unit,
            counts=[int(x.sum()) for x in (r,w,a)],
            terminal_errors=[int((x&z).sum()) for x,z in ((r,c>0),(w,c>0),(a,c<0))],
            withdrawal=actual/unit,matched=(actual+lottery)/unit,
            refusal=None if key=="original" else -int((b+keep*c)[r].sum())/unit,
            actions="".join(LABELS[v] for v in trial.astype(int)+a))
    compare={k:deletion((outcome["learn4"]-x)/(4*UNIT)) for k,x in outcome.items() if k!="learn4"}
    advantage=[float((outcome[f"learn{i}"]-outcome[f"rotate{i}"]).mean()/(4*UNIT)) for i in (2,3,4)]
    verdict={k:min(v["mean"],*v["omit_path"],*v["omit_set"])>0
             for k,v in compare.items() if k in ("accept","mean","pooled","rotate4")}
    verdict["growing"]=advantage[2]>advantage[1]>advantage[0]
    verdict.update({k:stats["learn4"][k]>0 for k in ("refusal","withdrawal","matched")})
    return dict(n=len(c),failed=int(examples[:,5].sum()),results=stats,coefficients=pars,
                paired=compare,advantage=advantage,checks=verdict,pass_all=all(verdict.values()))

def main():
    tables={y:cohort(y) for y in (2020,2021)}
    report={}
    for year in tables:
        value=report[year]=evaluate(tables[year],tables[4041-year])
        print(year,value["n"],value["failed"],value["checks"],value["advantage"])
        for name,a in value["results"].items():
            print(name,round(a["regret"],7),a["counts"],a["terminal_errors"],
                  *(round(a[k] or 0,7) for k in ("refusal","withdrawal","matched")))
    return report


if __name__=="__main__":
    main()
