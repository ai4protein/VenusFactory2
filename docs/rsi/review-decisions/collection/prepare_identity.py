"""Prepare only de-identified bibliographic matching requests, locally."""
from prior_screen import aliases,synergy,normalize,need,digest,key,u
import past_reviews as past
from collections import defaultdict, Counter
import json, re
from pathlib import Path
IDENTITY="70d80410ff91af0e7817bbc6320b56ab8eb263411ea8c23096ca0be44baf0f26"
PRIVATE=Path("../blind_public_source")
TERMS=PRIVATE/"unordered_terms.json"
PUBLIC=Path("before_requests.json")
SKIP=frozenset(("and the was are were this with how for from has these has have had has been having some all among but "
                "into under over can when not using use who whom what when whether between their then than both that "
                "about about without through such among one two three its our other does why which also more same "
                "each which after before where here there those out any most less during non nor").split())

def wire(v):
    return (json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True)+"\n").encode()

def write(path,v):
    if path.exists():
        need(not path.is_symlink() and path.read_bytes()==wire(v),"inconsistent file")
    else:
        with path.open("xb") as f:
            f.write(wire(v))

def check():
    need(digest(Path("IDENTITY.md").read_bytes())==IDENTITY,"identity plan")
    need(digest(Path("UNION.md").read_bytes())==u.LOCK,"role plan")
    need(not PRIVATE.is_symlink() and not TERMS.is_symlink(),"cache")
    need(digest(Path("PAST_REVIEWS.md").read_bytes())==past.LOCK,"review plan")
    base=json.loads(Path("title_counts.json").read_bytes())
    need(base["union"]==u.LOCK and base["filtered"]["eligible"]>=70,"prior stop")
    return base

def terms(s):
    words=set(s.split())
    allowed={w for w in words if re.fullmatch("[a-z]{3,30}",w) and w not in SKIP}
    ordered=sorted(allowed,key=lambda w:(-len(w),w))[:6]
    if set(ordered)==words:
        ordered=ordered[:-1]
    if len(ordered)<3:
        return []
    need(set(ordered)<words,"minimization")
    return ordered

def incompatible(title,words,previous):
    return any(title==t or past.related(words,w) for t,w in previous)

def prepare(data,titles,probes,blocked,meta):
    cds={c for r in meta for c in r["cds"]}
    previous=[(k,v) for r in meta for k,v in r["titles"]]
    topic={}
    seen={}
    pub=defaultdict(dict)
    sign={}
    for a,q,p in data:
        fs=set(u.CD.findall(a.lower()))
        if len(fs)!=1:
            continue
        f,=fs
        if f in blocked:continue
        norm=normalize(q)
        need(norm and seen.setdefault(f,key(norm))==key(norm),"review consistency")
        if f not in topic:
            tokens=set(norm.split())
            topic[f]=key(norm) if tokens & u.WORDS else ""
            if topic[f]:
                sign[f]=(bool({"protein","proteins"} & tokens),past.words(norm))
        if not topic[f] or not p:continue
        n=normalize(p)
        if len(n)<30 or len(n.split())<5:continue
        h=key(n)
        if bytes.fromhex(h) in titles or h in probes:continue
        pub[f][h]=terms(n)
    full={f:v for f,v in pub.items() if len(v)>=10}
    removed={f for f in full if f in cds or incompatible(topic[f],sign[f][1],previous)}
    short={f:{k:t for k,t in v.items() if t} for f,v in full.items() if f not in removed}
    kept={f:v for f,v in short.items() if len(v)>=10}
    graph={f:(topic[f],set(v),sign[f][0]) for f,v in kept.items()}
    payload=dict(queries={k:t for v in kept.values() for k,t in v.items()},
                 families={key(f):[h,sorted(ks),literal] for f,(h,ks,literal) in graph.items()})
    info=dict(families_before=len(full),pairs_before=sum(map(len,full.values())),
              overlap=len(removed),before_minimum=len(short),eligible=len(graph),
              literal=sum(r[-1] for r in graph.values()),pairs=sum(len(r[1]) for r in graph.values()),
              unique=len(payload["queries"]),**u.components(graph))
    return payload,info

def main():
    base=check()
    info,_,titles,_,probes=aliases()
    need(info==base["inventory"],"inventory change")
    refs=past.collect()
    need(len(refs)==115 and len(set(r["publication"] for r in refs))==115,"review DOIs")
    need({r["publication"] for r in refs}==set(map(key,synergy())),"review identity")
    print("verified historical review DOI coverage",len(refs),flush=True)
    payload,counts=prepare(u.pairs(),titles,probes,u.historical(),refs)
    need(counts["families_before"]==base["filtered"]["eligible"] and
         counts["pairs_before"]==base["filtered"]["qualifying_pairs"],"reconciliation")
    record=dict(plan=IDENTITY,source=u.SOURCE,review_aliases=digest(wire(refs)),
                before=digest(wire(base)),screen=counts,requests=digest(wire(payload)))
    write(PUBLIC,record)
    if counts["eligible"]>=70:
        write(TERMS,payload)
    print(counts)

if __name__=="__main__":
    main()
