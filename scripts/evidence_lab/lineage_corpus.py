"""Closed metadata inventory for the 2021 and 2020 review bibliographies."""
from collections import Counter
from pathlib import Path

from scripts.evidence_lab import lineage_corpus_history as h, trial_citations as trial
from scripts.evidence_lab import fetch_trial_titles as e

YEARS = ("2021","2020")
LIMIT = 600
MIN_GROUPS = 60
SALT = "vf-lineage-review|"
require = h.require


def query(year):
    require(year in YEARS,"year")
    return e.QUERY.replace("2025-",year+"-")


def blocked(docs,lists):
    """Include every raw bibliographic title, even those lacking a PMID."""
    ids,keys = set(),set()
    for rows in (docs,*lists.values()):
        for item in rows:
            p=item["id"].strip()
            if item["source"]=="MED" and p.isascii() and p.isdecimal() and int(p):
                ids.add(str(int(p)))
            title=h.normal(item["title"])
            if title:
                keys.add(h.title_hash(title))
    return ids,keys


def plan(year,docs,old,opposite,limit=LIMIT):
    ids,keys=old
    raw,names=opposite
    require(len({r["id"] for r in docs})==len(docs),"duplicate search identifier")
    candidates={}
    for row in docs:
        p=row["id"]
        title=h.normal(row["title"])
        if (h.decimal(p) and row["source"]=="MED" and p not in ids and p not in raw
                and row["isOpenAccess"]==row["hasReferences"]=="Y"
                and row["firstPublicationDate"].startswith(year+"-")
                and {"protein","proteins"} & set(title.split())
                and h.title_hash(title) not in keys and h.title_hash(title) not in names):
            candidates[p]=title
    unique={}
    for p in sorted(candidates,key=lambda p:e.sha(SALT+year+"|"+p)):
        unique.setdefault(candidates[p],p)
    return dict(hits=len(docs),eligible=len(candidates),unique=len(unique),
                selected=list(unique.values())[:limit])


def cohort(docs,history):
    raw={year:blocked(docs[year],{}) for year in YEARS}
    return {y:plan(y,docs[y],history,raw[other]) for y,other in zip(YEARS,reversed(YEARS))}


def inventory(docs,selection,lists,history,opposite):
    ids,keys=history
    cross,titles=opposite
    by_id={row["id"]:h.normal(row["title"]) for row in docs}
    query_titles=set(by_id.values())
    require(len(selection)==len(set(selection))==len(lists) and set(selection)==set(lists)
            and all(by_id[p] for p in selection) and len({by_id[p] for p in selection})==len(selection),
            "incomplete bibliography")
    total,candidates,owners,names,aliases,unused=trial._collect(selection,lists)
    del unused["prior"],unused["too_small"],unused["remainder"]
    eligible=[]
    query_removed=Counter()
    for seed in selection:
        name=h.title_hash(by_id[seed])
        if seed in ids or name in keys or seed in cross or name in titles:
            reason="historical" if seed in ids or name in keys else "cross_year"
            query_removed[reason]+=1
            unused["removed_query"]+=len(candidates[seed])
            continue
        usable=[]
        for p in candidates[seed]:
            if not h.decimal(p):
                unused["noncanonical"]+=1
            elif p in ids:
                unused["prior_id"]+=1
            elif p in cross:
                unused["cross_id"]+=1
            elif p in by_id:
                unused["review_id"]+=1
            elif len(names[p])!=1:
                unused["inconsistent"]+=1
            elif len(owners[p])!=1:
                unused["shared"]+=1
            else:
                title=next(iter(names[p]))
                key=h.title_hash(title)
                if key in keys:
                    unused["prior_title"]+=1
                elif key in titles:
                    unused["cross_title"]+=1
                elif title in query_titles:
                    unused["review_title"]+=1
                elif len(aliases[title])!=1:
                    unused["alias"]+=1
                else:
                    usable.append(p)
        if len(usable)<trial.MINIMUM:
            query_removed["too_small"]+=1
            unused["too_small"]+=len(usable)
        else:
            eligible.append((seed,usable))
    used=len(eligible)//trial.GROUP*trial.GROUP
    query_removed["remainder"]=len(eligible)-used
    unused["remainder"]=sum(len(papers) for _,papers in eligible[used:])
    groups=[]
    for first in range(0,used,trial.GROUP):
        entries=eligible[first:first+trial.GROUP]
        groups.append(([p for p,_ in entries],trial._partition(i for _,papers in entries for i in papers)))
    queries={s:by_id[s] for s,_ in eligible[:used]}
    texts={p:next(iter(names[p])) for _,papers in eligible[:used] for p in papers}
    origin={p:s for s,papers in eligible[:used] for p in papers}
    count=sum(len(pool) for _,pools in groups for pool in pools)
    all_ids=queries.keys() | texts.keys()
    all_names={h.title_hash(t) for t in (*queries.values(),*texts.values())}
    require(len(queries)==used==len(selection)-sum(query_removed.values())
            and count==len(texts)==total-sum(unused.values())
            and len(all_ids)==len(all_names)==used+count
            and all_ids.isdisjoint(ids) and all_ids.isdisjoint(cross)
            and all_names.isdisjoint(keys) and all_names.isdisjoint(titles),"document balance or overlap")
    meta=dict(hits=len(docs),selected=len(selection),references=total,topics=len(groups),
              eligible=len(eligible),queries=used,candidates=count,removed_reviews=dict(query_removed),
              removed_references=dict(unused),source_sha256=trial._digest([docs,lists]),
              assignment_sha256=trial._digest([groups,origin]),titles_sha256=trial._digest([queries,texts]),
              retained_ids_sha256=h.roster_hash(all_ids),retained_titles_sha256=h.digest(b"".join(sorted(all_names))),
              sufficient=len(groups)>=MIN_GROUPS)
    return meta,(groups,queries,texts,origin)


def both(years,docs,selected,refs,history):
    raw={year:blocked(docs[year],refs[year]) for year in years}
    inventories,parts={},{}
    for y,other in zip(years,reversed(years),strict=True):
        inventories[y],parts[y]=inventory(docs[y],selected[y],refs[y],history,raw[other])
    return inventories,parts


def pilot():
    """Reapply stronger exclusions to the archived selections. Never make requests."""
    from scripts.evidence_lab import direct_panels as d
    old=("2023","2022")
    ids,keys,meta=h.history(pilot=True)
    docs,selected,refs={},{},{}
    for year in old:
        folder=h.HOME/d.YEARS[year][0]
        rules,_,files,_,ledger=d._receipts(year,folder)
        pages=d._Pages(folder,rules,ledger)
        docs[year]=pages.collect()
        selected[year]=d._json(files["cohort.json"])["selected"]
        refs[year]={pid:pages.collect(pid) for pid in selected[year]}
        pages.finish()
        require(trial._digest([docs[year],refs[year]])==d._json(files["inventory.json"])["source_sha256"],
                "pilot source drift")
    out,_=both(old,docs,selected,refs,(ids,keys))
    for y in old:
        out[y]["eligible_search"]=plan(y,docs[y],(ids,keys),blocked(docs[old[1-old.index(y)]],{}))["unique"]
    return {"history":meta,"inventories":out}


def build(folder, *, score=False):
    """Read a complete, verified inventory. Scoring requires a separate explicit opening."""
    if type(score) is not bool:
        raise TypeError("score must be boolean")
    from scripts.evidence_lab import lineage_corpus_fetch as fetch
    meta,parts=fetch.verify(folder)
    if not score:
        return meta
    require(all(m["sufficient"] for m in meta.values()),"insufficient groups")
    return {year:dict(meta=meta[year],rows=trial._panel(*parts[year])) for year in YEARS}
