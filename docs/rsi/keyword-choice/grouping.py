"""Build fixed journal groups using identity and numeric word features only."""
from collections import Counter,defaultdict
from fractions import Fraction
import json
from frame_counts import TERMS,HERE,digest,wire,need
import frame_ids as roster
import blind_collect as source

DOMAINS=tuple(pair[0] for pair in TERMS)
UNIT=30
SPLIT=40
HOLD=60
REFERENCE=1000
MAX_TRAIN=250
SCHEDULE=roster.PRIVATE/"allocation.json"
REPORT=HERE/"capacity.json"

def collisions(rows):
    names=Counter(r[k] for _,_,r in rows.values() for k in ("title",) if r[k])
    summaries=Counter(r["abstract"] for _,_,r in rows.values() if r["abstract"])
    doi=Counter(h for _,_,r in rows.values() for h in r["dois"])
    linked=set(p for _,_,r in rows.values() for p in r["links"])
    return names,summaries,doi,linked

def exclude(row,hist,duplicates):
    sources,oldtitles,olddois,probes=hist
    title,abstract,dois=row["title"],row["abstract"],row["dois"]
    number=row["number"]
    names,summaries,freq,links=duplicates
    if any(number in group for group in sources):return "earlier_number"
    if not row["article"]:return "article"
    if row["version"] or number in links:return "links"
    if len(dois)>1:return "multiple_dois"
    if not title or not abstract or row["na"]<40:return "text"
    if bytes.fromhex(title) in oldtitles:return "historical_title"
    if not olddois.isdisjoint(dois):return "historical_doi"
    if digest(number.encode()) in probes or title in probes or not probes.isdisjoint(dois):return "probe"
    if names[title]>1:return "shared_title"
    if summaries[abstract]>1:return "shared_abstract"
    if any(freq[d]>1 for d in dois):return "shared_doi"
    if not row["journal"]:return "no_journal"
    if not row["topic_ok"]:return "vocabulary"
    if not row["authors"]:return "author_information"
    if row["exposed"]:return "keyword_heading"
    if not row["documented"]:return "undocumented"
    if len(row["x"])<4:return "few_candidates"
    return None

def article_order(i):
    return digest(("journal-choice-v1/"+i).encode("ascii"))

def owner(freq,totals):
    return max((k for k in DOMAINS if freq[k]),key=lambda k:Fraction(freq[k],totals[k]))

def separate(rows,hist):
    rejected={k:Counter() for k in DOMAINS}
    duplicates=collisions(rows)
    sizes=defaultdict(Counter)
    totals=Counter()
    for i,(t,y,r) in rows.items():
        need(i==r["number"] and t in DOMAINS,"identity")
        reason=exclude(r,hist,duplicates)
        if reason:rejected[t][reason]+=1
        else:
            sizes[r["journal"]][t]+=1
            totals[t]+=1
    assignments={j:owner(s,totals) for j,s in sizes.items()}
    raw=defaultdict(set)
    keys={}
    kept={t:defaultdict(list) for t in DOMAINS}
    for i in sorted(rows,key=article_order):
        t,_,row=rows[i]
        if exclude(row,hist,duplicates):continue
        j=row["journal"]
        if assignments[j]!=t:
            rejected[t]["another_topic"]+=1
            continue
        for a in row["authors"]:raw[a].add(j)
        if any(key in keys and keys[key]!=j for key in row["authors"]):
            rejected[t]["another_journal"]+=1
            continue
        for a in row["authors"]:keys[a]=j
        kept[t][j].append(i)
    counts={}
    for t in DOMAINS:
        starts=sum(t==k for k,_,_ in rows.values())
        retained=sum(map(len,kept[t].values()))
        accepted={i for ids in kept[t].values() for i in ids}
        need(starts==sum(rejected[t].values())+retained==sum(rejected[t].values())+len(accepted),"lost article")
        counts[t]=dict(initial=starts,removed=dict(rejected[t]),before_assignment=totals[t],
                       available=retained,journals=len(kept[t]),
                       no_doi=sum(not rows[i][2]["dois"] for i in accepted))
    return kept,dict(domains=counts,multiple_topics=sum(len(s)>1 for s in sizes.values()),
                     author_keys_across_journals=sum(len(s)>1 for s in raw.values()))

def rank(keys):
    return digest(("group-v1/"+"/".join(sorted(keys))).encode("ascii"))

def allocate(venues):
    ordered=sorted(venues,key=lambda j:(-len(venues[j]),j))
    fit=[]
    trained=[]
    block=[]
    donors=[]
    blocks=[]
    dropped=0
    for j in ordered:
        items=venues[j]
        if len(fit)<REFERENCE:
            chunk=items[:min(MAX_TRAIN,REFERENCE-len(fit))]
            fit.extend(chunk)
            trained.append(j)
        else:
            chunk=items[:UNIT-len(block)]
            block.extend(chunk)
            donors.append(j)
            if len(block)==UNIT:
                blocks.append((rank(donors),block))
                donors=[]
                block=[]
        dropped+=len(items)-len(chunk)
    need(len(set(k for k,_ in blocks))==len(blocks),"block identity")
    groups=[v for _,v in sorted(blocks)]
    sizes=[len(venues[j]) for j in trained]
    nfit=len(fit)
    stats=dict(fitted=nfit,fit_journals=len(trained),fit_available=sum(sizes),groups=len(groups),
               group_available=sum(len(venues[k]) for k in ordered if k not in trained),
               partial=len(block),discarded=dropped,unused_complete=max(0,len(groups)-SPLIT-HOLD),
               eligible=(nfit==REFERENCE and len(groups)>=SPLIT+HOLD))
    need(nfit+UNIT*len(groups)+len(block)+dropped==sum(map(len,venues.values())),"sampling flow")
    return dict(fit=fit,development=groups[:SPLIT],assessment=groups[SPLIT:SPLIT+HOLD]),stats

def check_groups(rows,partitions):
    seen={}
    for t in DOMAINS:
        d=partitions[t]
        blocks=[d["fit"],*d["development"],*d["assessment"]]
        for index,block in enumerate(blocks):
            tag=(t,index)
            need(index==0 or len(block)==UNIT,"block")
            for i in block:
                u,_,p=rows[i]
                need(u==t and ("record",i) not in seen,"overlap")
                seen["record",i]=tag
                fields=[("venue",p["journal"]),("title",p["title"]),("abstract",p["abstract"])]
                fields.extend(("author",a) for a in p["authors"])
                fields.extend(("doi",a) for a in p["dois"])
                for k in fields:
                    need(seen.setdefault(k,tag)==tag,"cross-block link")
    return Counter(k for k,_ in seen)


def plan(rows,hist):
    venues,counts=separate(rows,hist)
    partitions={}
    for t in DOMAINS:
        partitions[t],sample=allocate(venues[t])
        counts["domains"][t]["sample"]=sample
    keys=check_groups(rows,partitions)
    valid=all(d["sample"]["eligible"] for d in counts["domains"].values())
    return partitions,dict(**counts,checked=dict(keys),eligible=valid,allocation=digest(wire(partitions)))

def main(live):
    import screen_checks as checks
    data,hist=source.eligible()
    pin=checks.bind(hist)
    need(json.loads(source.SEAL.read_bytes())==data,"changed roster")
    records=source.collect(False)
    checks.validate_local()
    partitions,stats=plan(records,hist)
    stats['independent']=checks.disjoint(records,partitions,stats)
    stats['coverage']=checks.flow(records,hist,stats)
    output=dict(plan=source.MASK,earlier=pin,receipts=digest(source.PUBLIC.read_bytes()),**stats)
    if live:
        roster.write(REPORT,output)
        if stats["eligible"]:roster.write(SCHEDULE,partitions)
    need(wire(output)==REPORT.read_bytes(),"output drift")
    if stats["eligible"]:need(SCHEDULE.read_bytes()==wire(partitions),"allocation drift")
    else:need(not SCHEDULE.exists(),"unexpected allocation")
    print(json.dumps(stats,sort_keys=True))

if __name__=="__main__":
    import sys
    need(sys.argv[1:] in (["--assign"],["--verify"]),"mode")
    main(sys.argv[1]=="--assign")
