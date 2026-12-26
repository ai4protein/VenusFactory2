"""Replay the alias audit. No relevance labels are expected or read."""
from collections import Counter,defaultdict
from itertools import combinations
from hashlib import sha256
import json
import statistics
from audit import HERE,inputs,census,universe,f
from title_keys import packets,check,old,binary


def load():
    events=[json.loads(line) for line in (HERE/"metadata.jsonl").read_bytes().splitlines()]
    available={}
    index=0
    for page,group in packets():
        for attempt in range(1,4):
            start,end=events[index:index+2]
            index+=2
            match=dict(page=page,request=old._request_hash(group),requested=len(group),attempt=attempt)
            check(start["event"]=="request" and all(x.items()<=event.items() for event in (start,end) for x in [match]))
            check(start["utc"]<=end["utc"] and (index==2 or events[index-3]["utc"]<=start["utc"]))
            if end["event"]=="failure":
                check(attempt<3)
                continue
            raw=(HERE/"title-hashes-private"/str(page)).read_bytes()
            doc=json.loads(raw)
            check(end["event"]=="success" and sha256(raw).hexdigest()==end["projection"])
            check(len(doc)==end["count"] and set(doc)<=set(group) and raw==binary(doc))
            for pid,v in doc.items():
                if v is not None:
                    key=bytes.fromhex(v)
                    check(len(key)==32 and key.hex()==v and int(pid) not in available)
                    available[int(pid)]=key
            break
    check(index==len(events))
    return available,dict(pages=31,attempts=index//2,failures=index//2-31,hashes=len(available))

def filter_titles(rows,ids,names,lookup):
    count=Counter(p for pairs in rows.values() for _,p in pairs)
    repeated=Counter(lookup.values())
    live=defaultdict(list)
    stats=defaultdict(Counter)
    for year,pairs in rows.items():
        for topic,p in pairs:
            if str(p) in ids:
                k="historical_id"
            elif count[p]>1:
                k="shared_id"
            elif p not in lookup:
                k="unavailable"
            elif lookup[p] in names:
                k="historical_title"
            elif repeated[lookup[p]]!=1:
                k="shared_title"
            else:
                k="kept"
                live[year,topic].append(p)
            stats[year][k]+=1
    return live,stats

def related(rows,focus,denom):
    """Unfiltered candidate pools, connected if overlap >= 1/denom of smaller."""
    parents={k:k for k in focus}
    def root(k):
        while parents[k]!=k:
            k=parents[k]
        return k
    edges=cross=0
    for i,j in combinations(sorted(focus),2):
        u,v=rows[i],rows[j]
        if denom*len(u&v)>=min(len(u),len(v)):
            edges+=1
            cross+=int(i[0]!=j[0])
            parents[root(i)]=root(j)
    sizes=Counter(root(i) for i in parents)
    return dict(topics=len(focus),links=edges,cross_year=cross,
                components=len(sizes),largest=max(sizes.values(),default=0),
                clusters_by_size=Counter(sizes.values()))

def coverage(rows,live,stats):
    raw=defaultdict(set)
    for year,pairs in rows.items():
        for topic,p in pairs:
            raw[year,topic].add(p)
    years={}
    for year,ps in rows.items():
        sizes=[len(live[k]) for k in raw if k[0]==year]
        n=stats[year]
        check(sum(n.values())==len(ps) and sum(sizes)==n["kept"])
        years[year]=dict(filter_counts={k:n[k] for k in ("historical_id","shared_id","unavailable",
                      "historical_title","shared_title","kept")},topics=len(sizes),
                      empty=sizes.count(0),min=min(sizes),median=statistics.median(sizes),max=max(sizes),
                      blocks={k:dict(eligible=sum(m>=3*k for m in sizes),
                                   papers=sum(m for m in sizes if m>=3*k),
                                   used=3*k*sum(m>=3*k for m in sizes)) for k in (60,100)})
    diagnostics={k:{d:related(raw,[t for t in raw if len(live[t])>=3*k],d)
                    for d in (10,5,2)} for k in (0,60,100)}
    return years,diagnostics

if __name__=="__main__":
    titles,meta=load()
    ids,names=universe()
    rows=inputs()
    frozen=json.loads((HERE/"roster.json").read_bytes())
    check(frozen["prior_sha256"]==f.h.roster_hash(ids))
    check(frozen["titles_sha256"]==sha256(b"".join(sorted(names))).hexdigest())
    check(all(frozen[k]==v for k,v in json.loads(binary(census(rows,ids))).items()))
    live,stats=filter_titles(rows,ids,names,titles)
    years,clusters=coverage(rows,live,stats)
    report=dict(metadata=meta,years=years,overlap=clusters)
    serialized=json.dumps(report,sort_keys=True,indent=2).encode()+b"\n"
    dest=HERE/"aliases.json"
    if dest.exists():
        check(serialized==dest.read_bytes())
    else:
        with dest.open("xb") as fp:
            fp.write(serialized)
    print(meta,years,clusters[60][5])
