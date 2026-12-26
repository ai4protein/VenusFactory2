"""Post hoc audit of activation at the supervisor level. No outcome optimization."""
from collections import Counter,defaultdict
import json
from pathlib import Path
from statistics import median


BASE=Path(__file__).resolve().parents[1]
BRANCH=("reject","accept","rollback")
ARM=("paired","mixed","pooled")


def read(filename):
    return json.loads((BASE/filename).read_bytes())


def case(offers,packet,arm,j):
    a=offers["parent"][str(packet)]
    b=offers[arm][str(packet)]
    h=round((sum(a[:20])-sum(b[:20]))/3200)
    x,y,z=((a[i]-b[i])/160 for i in (j,j+1,j+2))
    if x<=0:
        return "reject", (h,x,0), y+(z if x+y>0 else 0)
    if x+y>0:
        return "accept", (h,x,y), -z
    return "rollback", (h,x,y), z


def cells(spec,values):
    mask,dh,dx,_,_,pool=spec
    h,x,y=values
    def sign(v):
        return (v>0)-(v<0)
    digits=(sign(h),min(5,abs(h)//dh),sign(x),min(5,abs(x)//dx),
            sign(y),min(5,abs(y)//dx),sign(x+y))
    bits=tuple(d for i,d in enumerate(digits) if (mask>>i)&1)
    yield bits
    if pool:
        while bits:
            bits=bits[:-1]
            yield bits


def describe(name,offers):
    histories=read("decisions.json")["histories"]
    actions=read(f"supervision/{name}_choices.json")["aligned"]
    calibration={k:[] for k in BRANCH}
    for packet in range(1,25):
        for arm in ARM:
            for j in range(20,50,3):
                k,obs,value=case(offers,packet,arm,j)
                calibration[k].append((obs,value))
    result=[]
    for g in range(1,6):
        totals={k:Counter() for k in BRANCH}
        maxima={k:[] for k in BRANCH}
        for p in range(1,13):
            for key in BRANCH:
                spec=histories[str(p)][g-1]["retained"][key]
                bins=defaultdict(list)
                n,cutoff=spec[3:5]
                for obs,v in calibration[key]:
                    for group in cells(spec,obs):
                        bins[group].append(v)
                qualified={k:sum(v)/len(v) for k,v in bins.items() if len(v)>=n}
                maximum=max(qualified.values(),default=None)
                totals[key]["no_supported_cells"]+=maximum is None
                totals[key]["active_cells"]+=int(maximum is not None and maximum>cutoff)
                flips=0
                for j,codes in enumerate(actions[str(p)][g]):
                    for i,code in enumerate(codes):
                        branch,obs,_=case(offers,p+24+12*(i//3),ARM[i%3],50+j*3)
                        if branch!=key:
                            continue
                        effect=next((qualified[q] for q in cells(spec,obs) if q in qualified),None)
                        if effect is not None:
                            maxima[key].append(effect)
                        status=("unsupported" if effect is None else "nonpositive" if effect<=0 else
                                "below" if effect<=cutoff else "switch")
                        totals[key][status]+=1
                        different=code!={"reject":"R","accept":"A","rollback":"W"}[key]
                        if (status=="switch")!=different:
                            raise ValueError("Decision mismatch")
                        flips+=different
                totals[key]["activated_paths"]+=flips>0
        for key in BRANCH:
            counts=totals[key]
            results=[counts[k] for k in ("unsupported","nonpositive","below","switch")]
            thresholds=[histories[str(p)][g-1]["retained"][key][4] for p in range(1,13)]
            sizes=[histories[str(p)][g-1]["retained"][key][3] for p in range(1,13)]
            result.append([g,key,len(calibration[key]),median(sizes),median(thresholds),
                           min(thresholds),max(thresholds),round(max(maxima[key],default=0),4),
                           counts["no_supported_cells"],counts["active_cells"],counts["activated_paths"],
                           sum(results),*results])
    return result


def display():
    sections=["# Why a supervisor kept its original decision",
              "This diagnostic was added after scoring. It replays the recorded rules only. "
              "Each supervisor uses 720 historical examples across three initial actions. "
              "The minimum sample count n and threshold t (basis points) are medians across the "
              "12 paths. A qualifying cell contains at least n examples. An active cell also has "
              "a mean gain strictly greater than its own threshold. A path can have active cells "
              "but encounter none of them during assessment.",
              "For each test decision the first qualifying cell determines the action. The final four "
              "columns partition the opportunities. A positive estimated benefit at or below t "
              "does not trigger a change. The outcome of the assessed offer plays no role in this "
              "classification. The resulting switch indicator is checked against the archived decision."]
    for name,source in (("topics","forks/losses.json"),("evidence","replication/fork_losses.json")):
        sections.append("## "+("Topic recovery" if name=="topics" else "Evidence codes"))
        rows=["| G | Initial action | Examples | n | t | Min t | Max t | Largest matched mean | Paths with no qualifying cells | Paths with active cells | Paths switching | Decisions | Unsupported | Mean ≤ 0 | 0 < mean ≤ t | Switched |",
              "| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
        rows.extend("| "+" | ".join(map(str,r))+" |" for r in describe(name,read(source)))
        sections.append("\n".join(rows))
    return "\n\n".join(sections)


if __name__=="__main__":
    print(display())
