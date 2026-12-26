"""Audit only topic numbers and PubMed ID projection against all historical records."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import statistics
from scripts.evidence_lab import lineage_corpus_fetch as f

HERE=Path(__file__).resolve().parent
PINS={2017:"db8cf51016e6f51c313480d241abaf7173a4795578cb1d4589c80c4a2a8379ec",
      2018:"d5864df8c8727bdd3d7ce34c4e50d6d7015cb14f33808456177c00e81689de9e"}

def census(rows,ids):
    frequency=Counter(v for year in rows.values() for _,v in year)
    by_year={}
    for year,ps in rows.items():
        topics=sorted({t for t,v in ps})
        live=[(t,p) for t,p in ps if str(p) not in ids]
        singleton=[(t,p) for t,p in live if frequency[p]==1]
        sizes=Counter(t for t,p in singleton)
        n=[sizes[t] for t in topics]
        by_year[year]=dict(n_topics=len(n),pmid_pairs=len(ps),distinct=len(set(p for t,p in ps)),
            remaining_pairs=len(live),removed_history_pairs=len(ps)-len(live),
            removed_shared_pairs=len(live)-len(singleton),unique_only=len(singleton),
            min=min(n),median=statistics.median(n),max=max(n),
            blocks={k:dict(eligible=sum(m>=3*k for m in n),
                           papers=sum(m for m in n if m>=3*k)) for k in (60,100)})
    return dict(prior_count=len(ids),distinct_raw=len(frequency),
                recurring_raw=sum(n>1 for n in frequency.values()),years=by_year)

def universe():
    _,_,(docs,_,refs,(ids,names))=f.run(f.h.ROOT,False)
    for year in f.c.YEARS:
        extra,titles=f.c.blocked(docs[year],refs[year])
        ids.update(extra)
        names.update(titles)
    return ids,names

def inputs():
    rows={}
    for year,pin in PINS.items():
        raw=(HERE/f"ids-private-{year}.json").read_bytes()
        if sha256(raw).hexdigest()!=pin:
            raise ValueError("Roster changed")
        rows[year]=json.loads(raw)
    return rows

if __name__=="__main__":
    ids,names=universe()
    rows=inputs()
    report=census(rows,ids)
    report["prior_sha256"]=f.h.roster_hash(ids)
    report["title_count"]=len(names)
    report["titles_sha256"]=sha256(b"".join(sorted(names))).hexdigest()
    print(json.dumps(report,indent=2))
    with (HERE/"roster.json").open("x") as fp:
        print(json.dumps(report,indent=2),file=fp)
