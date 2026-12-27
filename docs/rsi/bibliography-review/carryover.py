"""Replay annual decisions with later measurements for every feasible parent."""
from pathlib import Path
import sys

from agent.scientist.evidence_lab.continuation import CalendarOffer, audit_path

import audit_tables
import evidence
import episodes
import forward
import learning
import scientist_replay
from tally import digest, need, protect, wire
import writing


def calendar(records,supplements,arm,line):
    """Reconstruct the changing pool for a single logged sequence."""
    labels = {forward.START}
    for record,supplement in zip(records,supplements,strict=True):
        item = record["decisions"][arm][line]
        offer = item["program"]
        name = None if offer is None else learning.fingerprint(offer)
        if name is not None:
            labels.add(name)
        paths = {**record["paths"],**supplement["extra"]}
        need(labels <= paths.keys(),"unmeasured historical option")
        levels = tuple((k,tuple(scientist_replay.counts(paths[k]))) for k in sorted(labels))
        total = 5*sum(b["questions"] for b in record["blocks"])
        need(total>0 and total%4==0,"stage budget")
        row = CalendarOffer(total//4,name,levels)
        yield row,item


def follow(stream,take,equal):
    """A suffix starts with the actual incumbent entering its first round."""
    rows = stream[take-1:]
    start = rows[0][1]["parent"]
    pool = {start}
    offers,actions = [],[]
    for row,item in rows:
        q = row.proposal
        if q is not None:
            pool.add(q)
        subset = tuple(pair for pair in row.measurements if pair[0] in pool)
        offers.append(CalendarOffer(row.slots,q,subset))
        actions.append(0 if item["upper"] is None else item["upper"]["action"])
    path = audit_path(start,tuple(offers),tuple(actions),equal_rounds=equal)
    for r,scale,(row,item) in zip(path.timeline,path.scale,rows,strict=True):
        need(r.parent==item["parent"] and (r.proposal if r.stages==3 else r.parent)==item["installed"],
             "observed parent changed")
        need(bool(r.reached)==(item["upper"] is not None),"offer status changed")
        if r.reached:
            for hits,cost in zip(r.local_costs,item["upper"]["costs"],strict=True):
                need(hits*episodes.PRICE==cost*row.slots*scale,"immediate accounting")
    return path


def disposition(row,g,scale,**keys):
    result = dict(**keys,g=g,scale=scale,earned=row.earned,
                  assigned_stages=row.stages,continuation=row.continuation)
    for i,kind in enumerate(("trial","installation","retention")):
        reached = i<row.reached
        x = row.immediate[i] if reached else None
        y = row.horizon[i] if reached else None
        result[kind+"_local"] = x
        result[kind+"_horizon"] = y
        result[kind+"_event"] = ("unreached" if not reached else
            "reversed" if x*y<0 else "tie_gained" if x and not y else
            "tie_lost" if y and not x else "unchanged")
    for i,k in enumerate(episodes.LOSSES):
        result["local_"+k] = row.local_costs[i]
        result["path_"+k] = row.path_costs[i]
    return result


def summarize(records,supplements):
    official = scientist_replay.verify(records)
    paths,stages = [],[]
    for arm in writing.ARMS:
        for line in writing.LINES:
            stream = list(calendar(records,supplements,arm,line))
            for first in (1,2):
                if first>len(stream):
                    continue
                for equal in (False,True):
                    route = follow(stream,first,equal)
                    key = dict(arm=arm,line=line,first=first,weight="equal" if equal else "slots")
                    status = [disposition(value,g,scale,**key) for g,(value,scale) in
                              enumerate(zip(route.timeline,route.scale,strict=True),first)]
                    for row in status:
                        need(row["earned"]==row["scale"]*official[row["g"]-1][arm][line],"assigned hits")
                    data = dict(**key,slots=route.slots,actual=route.observed,stay=route.stay,
                                advance=route.advance,low=route.myopic_low,high=route.myopic_high,
                                optimum=route.best,gap=route.best-route.myopic_high,
                                regret=route.best-route.observed,
                                immediate=sum(sum(x.local_costs) for x in route.timeline))
                    stages.extend(status)
                    paths.append(data)
    return dict(continuation=paths,attribution=stages)


def export(folder,source,destination):
    evidence.inspect(folder)
    names = evidence.data(folder/"evidence.json",evidence.RELEASE_INDEX)["files"]
    records = [evidence.data(folder/name,names[name])["evaluation"]
               for name in (f"generation_{g}.json" for g in range(1,6))]
    extras = evidence.data(source,None)
    forward.confirmed(records,extras)
    result = summarize(records,extras)
    need(len(result["continuation"])==96 and len(result["attribution"])==432,"all paths")
    files = audit_tables.write(destination,result)
    protect(destination/"continuation.json",wire(dict(evidence=evidence.RELEASE_INDEX,
            forward=digest(wire(extras)),tables=files)))
    return result


if __name__=="__main__":
    need(len(sys.argv)==4,"archive, forward supplement and destination required")
    tbl = export(*(Path(k) for k in sys.argv[1:]))
    for mode in ("slots","equal"):
        for first in (1,2):
            for arm in writing.ARMS:
                rows = [r for r in tbl["continuation"] if r["arm"]==arm and
                        r["weight"]==mode and r["first"]==first]
                fields = ("slots","actual","stay","advance","low","high","optimum","gap","regret","immediate")
                print(mode,first,arm,*(sum(r[k] for r in rows) for k in fields))
