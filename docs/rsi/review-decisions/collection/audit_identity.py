"""Post-collection audit of source identity and historical review exposure."""
from datetime import datetime
from collections import Counter,defaultdict
import json,re
from pathlib import Path
import prepare_identity as pre
from prepare_identity import check, aliases, past, need, wire, digest, key, write, PRIVATE, IDENTITY, u
import lookup as w
import linkage as first

LOCK="87173f4b991c78aff6b5c109e8609c41e082d5510774ed76f7d7424275c3af52"
EXPOSURE=PRIVATE/"query_exposures.json"
BOUND=Path("optimistic.json")

def immutable():
    need(digest(Path("RECHECK.md").read_bytes())==LOCK,"recheck")
    need(digest(Path("lookup.py").read_bytes())=="195e7307ad887c5bd4cff7e69b51050492ac9f05cdec121ef95504c129263a57","decoder")
    need(digest(Path("linkage.py").read_bytes())=="83c2b644c0587aac3c8677f0c155f181f8f81f0e07d538632e212be58bf7d9a4","identity")
    return check()

def hexdigest(v):
    return type(v) is str and re.fullmatch("[0-9a-f]{64}",v) is not None

def audit_log(events,path,plan):
    history=defaultdict(list)
    last=None
    for e in events:
        need(e["plan"]==plan and hexdigest(e["query"]) and e["kind"] in ("esearch","efetch"),"unexpected provenance")
        now=datetime.fromisoformat(e["utc"])
        if last is not None:need((now-last).total_seconds()>0.5,"interval")
        last=now
        log=history[e["query"]]
        need(e["attempt"]==len(log)+1<=4 and ("saved" in e)!=("failure" in e),"invalid attempt")
        if log:
            gap=(now-datetime.fromisoformat(log[-1]["utc"])).total_seconds()
            need(gap>=[0,4.95,11.95,29.95][len(log)] and log[-1].get("failure") and
                 e["requested"]==log[-1]["requested"] and e["kind"]==log[-1]["kind"],"retry")
        if "saved" in e:
            need(e["status"]==200 and hexdigest(e["response"]) and hexdigest(e["saved"]) and
                 0<e["bytes"]<=33554432,"payload")
        log.append(e)
    need(all("saved" in h[-1] for h in history.values()),"unresolved")
    need(path.is_dir() and not path.is_symlink() and {p.name for p in path.iterdir()}=={x+".json" for x in history},"orphan file")
    return history

def read(kind,parts,logs,seen,folder=w.CACHE):
    token=key(w.request(kind,parts))
    row=logs[token][-1]
    p=folder/(token+".json")
    need(not p.is_symlink(),"unsafe cache")
    raw=p.read_bytes()
    need(row["kind"]==kind and row["requested"]==len(parts) and row["saved"]==digest(raw),"verification")
    data=json.loads(raw)
    need(wire(data)==raw,"noncanonical")
    seen.add(token)
    if kind=="esearch":
        ids=data["ids"]
        need(data["total"]==row["returned"] and
             len(ids)==min(data["total"],w.CAP) and sorted(set(ids),key=int)==ids and
             all(re.fullmatch("[1-9][0-9]{0,9}",i) for i in ids) and data["missing_terms"]>=0,"search pool")
    else:
        need(len(data)==row["returned"]==len(parts) and [x["pmid"] for x in data]==parts,"coverage")
        need(all((r["title"] is None or hexdigest(r["title"])) and type(r["year"]) is int and
                 type(r["links"]) is bool and sorted(set(r["dois"]))==r["dois"] and all(map(hexdigest,r["dois"]))
                 for r in data),"projection")
    return data

def trace(q,groups,lookup):
    """Iterative reconstruction. Retain every identifier, even from partial searches."""
    stack=list(reversed(groups))
    pools={}
    flagged=set()
    seen=set()
    leaf=set()
    panels=[]
    splits=0
    while stack:
        chunk=stack.pop()
        r=lookup([q[k] for k in chunk])
        ids=r["ids"]
        seen.update(ids)
        if r["total"]>w.CAP:
            if len(chunk)>1:
                splits+=1
                m=len(chunk)//2
                stack.extend([chunk[m:],chunk[:m]])
            else:
                pools[chunk[0]]=None
        else:
            leaf.update(ids)
            if r["missing_terms"]>0:
                flagged.update(chunk)
            panels.append((chunk,r))
            for t in chunk:
                pools[t]=ids
    need(set(pools)==set(q) and leaf<=seen,"search coverage")
    return dict(leaf=leaf,seen=seen,panels=panels,pools=pools,flagged=flagged,splits=splits)

def retrieve():
    base=immutable()
    header,data=w.inputs()
    q=data["queries"]
    groups=list(w.batches(q))
    need([x for g in groups for x in g]==sorted(q) and
         all(len(g)<=12 and len(w.request("esearch",[q[t] for t in g]))<=1850 for g in groups),"grouping")
    records=[json.loads(s) for s in w.LOG.read_bytes().splitlines()]
    logs=audit_log(records,w.CACHE,IDENTITY)
    seen=set()
    parts=trace(q,groups,lambda tokens: read("esearch",tokens,logs,seen))
    ids=sorted(parts["leaf"],key=int)
    rows=[]
    for j in range(0,len(ids),180):
        rows.extend(read("efetch",ids[j:j+180],logs,seen))
    need(set(logs)==seen,"orphan request")
    report=json.loads(Path("id_inventory.json").read_bytes())
    need(report==dict(identity=IDENTITY,plan=header["requests"],groups=len(groups),
         queries=len(q),overfull=sum(r is None for r in parts["pools"].values()),
         identifiers=len(ids),responses=len(seen),attempts=len(records),audit=digest(w.LOG.read_bytes()),
         pools=digest(wire(parts["pools"])),projected=digest(wire(rows))),"inventory")
    prior=sorted(parts["seen"],key=int)
    write(EXPOSURE,prior)
    facts=dict(partial=len(prior)-len(ids),total_ids=len(prior),terminal=len(ids),
               terminal_missing=len(parts["flagged"]),splits=parts["splits"],
               excessive=report["overfull"],attempts=len(records),success=len(logs),
               requests=digest(wire(report)),exposure=digest(wire(prior)))
    return data,parts,rows,facts

def prior_sets():
    base=immutable()
    info,old,titles,dois,probes=aliases()
    need(base["inventory"]==info,"alias inventory")
    return old,titles,dois,probes

def adjusted(prior,rows):
    old,titles,dois,probes=prior
    reviews=past.collect()
    need(len(reviews)==115 and digest(wire(reviews))==json.loads(pre.PUBLIC.read_bytes())["review_aliases"],"review linkage")
    pub={r["publication"] for r in reviews}
    related={d for r in reviews for d in r["related"]}|pub
    names={bytes.fromhex(t) for r in reviews for t,_ in r["titles"]}
    overlap=dict(review_dois=len(pub),with_related=len(related),signatures=len(names),
                 matched_dois=sum(not related.isdisjoint(r["dois"]) for r in rows),
                 matched_titles=sum(bool(r["title"]) and bytes.fromhex(r["title"]) in names for r in rows))
    return (old,titles|names,dois|related,probes),overlap

def variant(data,pools,rows,prior,blocked):
    index=first.index_publications(rows)
    keep={}
    counts=Counter()
    for t,ids in pools.items():
        reason,pmid=first.classify(t,ids,index,prior)
        if t in blocked:
            reason,pmid="quarantined",None
        counts[reason]+=1
        if pmid:keep[t]=pmid
    need(len(keep)==len(set(keep.values())) and set(pools)==set(data["queries"]),"injective")
    families=first.graph(data["families"],keep)
    final={p for _,ps,_ in families.values() for p in ps}
    stats=u.components(families)
    need(stats["shared_families"]<=49,"new title link")
    facts=dict(flow=dict(counts),eligible=len(families),literal=sum(k[-1] for k in families.values()),
               distinct=len(final),no_doi=sum(not index[0][p]["dois"] for p in final),
               all_missing_doi=sum(not index[0][p]["dois"] for p in keep.values()),
               pairs=sum(len(row[1]) for row in families.values()),**stats)
    return facts,{t:v for t,v in keep.items() if v in final}

def bound(data,parts,rows,before,hist):
    historical,overlap=adjusted(hist,rows)
    main,original=variant(data,parts["pools"],rows,hist,set())
    refs,cross=variant(data,parts["pools"],rows,historical,set())
    final,keep=variant(data,parts["pools"],rows,historical,parts["flagged"])
    need(keep.items()<=cross.items()<=original.items(),"unexpected additions")
    summary=dict(plan=LOCK,coverage=before,overlap=overlap,primary=main,aliases=refs,
                 restricted=final,permitted=final["eligible"]>=70,
                 match=digest(wire(keep)))
    write(BOUND,summary)
    return summary,keep

def main():
    data,parts,rows,facts=retrieve()
    print(facts,flush=True)
    results,_=bound(data,parts,rows,facts,prior_sets())
    print("optimistic",results["primary"]["eligible"],results["aliases"]["eligible"])
    print(results["restricted"])
    print("second audit warranted",results["permitted"])

if __name__=="__main__":main()
