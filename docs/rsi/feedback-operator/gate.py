"""One-step comparisons of every delivered update against its own parent."""
from __future__ import annotations

import json
from pathlib import Path
from statistics import mean


UNIT = 16000
WEIGHTS = {"accept": 1, "reject": 0, "rollback": .5, "failed": 0}


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def units(row):
    scaled = [x*UNIT for x in row]
    require(len(row)>=2 and all(0<=v<=100*UNIT and abs(v-round(v))<1e-6 for v in scaled),
            "Expected losses on integer credit scale")
    return list(map(round,scaled))


def sign(x):
    return int(x>0)-int(x<0)


def decision(event, previous, offered, retained):
    status=event["action"]
    a,b,c=event["savings"]
    failure=bool(event["error"])
    expected=("failed" if failure else "reject" if a<=0 else "rollback" if a+b<=0 else "accept")
    require(status==expected and (not failure or (a,b,c)==(0,0,0)), "Gate mismatch")
    if failure:
        offered=previous
    accepted=status=="accept"
    require(retained==(offered if accepted else previous), "Inheritance mismatch")
    diff=[x-y for x,y in zip(previous,offered,strict=True)]
    gain=sum(diff)
    even,odd=sum(diff[::2]),sum(diff[1::2])
    cross=(even if odd>0 else 0)+(odd if even>0 else 0)
    total=len(diff)*UNIT
    now=gain if accepted else 0
    dev={"reject":0,"rollback":b,"accept":b+c,"failed":0}
    return dict(action=status, c=c, delta=gain/total, chosen=now/total, raw=now,
                half_a=even/(UNIT*len(diff[::2])), half_b=odd/(UNIT*len(diff[1::2])),
                agreed_halves=sign(even)==sign(odd)!=0, opposite=c*gain<0,
                sign_tie=not (c and gain),wrong=now<max(0,gain),
                terminal_gap=(max(0,gain)-now)/total, crossed_gap=(cross-now)/total,
                exposure_gap=(max(0,gain)-WEIGHTS[status]*gain)/total,
                dev_gap=(max(dev.values())-dev[status])/(2*200*2304))


def review(decisions,levels):
    items=[]
    for p in map(str, range(1,13)):
        history=decisions["histories"][p]
        require(len(history)==5, "Incomplete history")
        actual=list(map(units,levels["aligned"][p]))
        require(len(actual)==6 and len(levels["install"][p])==6,"Incomplete series")
        cumulative=0
        for g in range(2,6):
            offer=units(levels["install"][p][g])
            event=history[g-1]
            require(event["slot"]==f"g{g}-p{p}", "Wrong update")
            row=decision(event,actual[g-1],offer,actual[g])
            cumulative+=row["raw"]
            items.append(dict(path=int(p),generation=g,**row))
        require(cumulative==sum(actual[1])-sum(actual[-1]), "Chain does not telescope")
    return items


def table(columns, rows):
    def line(values):
        return "| "+" | ".join(f"{x:.6f}" if type(x) is float else str(x) for x in values)+" |"
    return "\n".join([line(columns),line(["---"]*len(columns)),*map(line,rows)])


def markdown(items):
    def summary(key,values):
        def cell(label):
            return [r for r in items if r[key]==label]
        for label in values:
            subset=cell(label)
            if not subset:
                continue
            yield [label,len(subset),*(sum(r[k] for r in subset) for k in
                   ("wrong","opposite","sign_tie","agreed_halves")),
                   *(mean(r[k] for r in subset) for k in
                     ("delta","chosen","terminal_gap","crossed_gap","exposure_gap","dev_gap"))]
    columns=["Count","Terminal errors","C opposite","Either tied","Halves agree",
             "Offer","Realized","Hindsight gap","Crossed gap","Exposure gap","Development gap"]
    entries=[
        "# Transfer of individual upgrades",
        "The [diagnostic plan](GATE.md) defines the loss scale and additional assumptions. "
        "Each update is compared with its own parent on the same publication groups. "
        "All means are in percentage points per period. A positive offer favors the proposal. "
        "Only accepted offers contribute to the realized terminal gain.",
        "A terminal error means that the retained version lost to the alternative. "
        "C opposite counts conflicting nonzero signs between C and external gain. "
        "Either tied counts pairs with at least one zero. Halves agree requires matching nonzero "
        "signs on the two external halves. The crossed gap uses the other half to choose a version. "
        "It can be negative. The development gap uses actual B and C outcomes.",
        table(["Generation",*columns],summary("generation",range(2,6))),
        table(["Action",*columns],summary("action",WEIGHTS)),
        "## All updates",
        "C is the unscaled development saving. The two half columns are external mean gains. "
        "Repeated paths share articles and histories.",
        table(["Path","Generation","Decision","C","Offer","Even","Odd","Realized",
               "Hindsight gap","Crossed gap","Exposure gap","Development gap"],
              [[r[k] for k in ("path","generation","action","c","delta","half_a","half_b",
                               "chosen","terminal_gap","crossed_gap","exposure_gap","dev_gap")]
               for r in items])
    ]
    return "\n\n".join(entries)


if __name__=="__main__":
    folder=Path(__file__).resolve().parent
    def load(name):
        return json.loads((folder/(name+".json")).read_bytes())
    print(markdown(review(load("decisions"),load("losses"))))
