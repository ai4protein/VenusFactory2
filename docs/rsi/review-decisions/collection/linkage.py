"""Reconcile known aliases with complete exact title matches. No labels or scores."""
import json
from pathlib import Path
from collections import defaultdict,Counter
import lookup as w
from prepare_identity import IDENTITY,aliases,digest,need,write,wire,key,check,u,PRIVATE

def index_publications(rows):
    all_pmids={}
    exact=defaultdict(set)
    source=defaultdict(set)
    for row in rows:
        k=row["pmid"]
        need(k not in all_pmids,"duplicate PMID")
        all_pmids[k]=row
        if row["title"]:exact[row["title"]].add(k)
        for d in row["dois"]:source[d].add(k)
    return all_pmids,exact,source

def classify(title,pool,index,prior):
    old,titles,dois,probes=prior
    articles,exact,source=index
    if pool is None:return "too_many",None
    hits=exact[title]
    if not hits or not hits.intersection(pool):return "unmatched",None
    if len(hits)!=1:return "ambiguous",None
    paper,=hits
    row=articles[paper]
    if not 1800<=row["year"]<=2022:return "outside_years",None
    if row["links"]:return "version",None
    if len(row["dois"])>1:return "multiple_dois",None
    if any(len(source[d])>1 for d in row["dois"]):return "doi_collision",None
    for label,seen in zip(("earlier","family","recent","early"),old,strict=True):
        if paper in seen:return label,None
    if title in probes or key(paper) in probes or any(d in probes for d in row["dois"]):
        return "probe",None
    if bytes.fromhex(title) in titles:return "title",None
    if any(d in dois for d in row["dois"]):return "doi",None
    return "retain",paper

def graph(families,keep):
    entries={}
    for k,(review,pubs,literal) in families.items():
        hits={keep[t] for t in pubs if t in keep}
        if len(hits)>=10:
            entries[k]=(review,hits,literal)
    return entries

def report(data,lookups,rows,prior):
    index=index_publications(rows)
    count=Counter()
    keep={}
    for title,found in lookups.items():
        stage,pmid=classify(title,found,index,prior)
        count[stage]+=1
        if pmid:
            keep[title]=pmid
    need(len(keep)==len(set(keep.values())),"many to one title match")
    need(len(lookups)==sum(count.values()) and set(data["queries"])==set(lookups),"queries")
    entries=graph(data["families"],keep)
    nmissing=sum(not index[0][v]["dois"] for v in keep.values())
    final={v for _,papers,_ in entries.values() for v in papers}
    stats=u.components(entries)
    need(stats["shared_families"]<=49,"new shared aliases")
    facts=dict(queries=len(lookups),outcomes=dict(count),matched_without_doi=nmissing,eligible=len(entries),
               distinct=len(final),no_doi=sum(not index[0][v]["dois"] for v in final),
               literal=sum(literal for _,_,literal in entries.values()),pairs=sum(len(r[1]) for r in entries.values()),
               passed=stats["components"]>=70,**stats)
    return facts,{t:key(x) for t,x in keep.items() if x in final}

def main():
    base=check()
    info,*prior=aliases()
    need(base["inventory"]==info,"alias inventory")
    facts,safe=report(*w.collect(),prior)
    table=dict(lock=IDENTITY,results=facts,source=digest(Path("id_inventory.json").read_bytes()),
               fingerprints=digest(wire(safe)))
    write(Path("linked_counts.json"),table)
    if facts["passed"]:
        write(PRIVATE/"eligible_publications.json",safe)
    print(facts)

if __name__=="__main__":main()
