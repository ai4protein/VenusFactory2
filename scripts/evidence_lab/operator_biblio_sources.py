"""Verify frozen bibliographic metadata, screen title aliases and assign document groups."""
from __future__ import annotations

from collections import Counter
from hashlib import sha256
from pathlib import Path
import re
import unicodedata

from scripts.evidence_lab import check_operator_split, operator_titles as titles
from scripts.evidence_lab.operator_biblio_ranking import CODES


BASE = Path(__file__).resolve().parents[2]/"docs/rsi/feedback-operator/replication"
ORDER = ("MOUSE","HUMAN","YEAST","ARATH","DROME","CAEEL")
REASONS = ("not_returned","empty_title","historical_title","mgi_title","upclass_title","duplicate_title")
ROSTER = "cd7f72f197888c5a7cdbb7fec1150a0e9ff7b415ebc05ff8be2ca167a911044d"
COUNTS = "b250d3f8caf6cc8422a407a7cb018f73b11591dee8e00218bed66332768bd676"
LEDGER = "c523b390ef3cab91e0677c42df471b85058fc46f7189267ef94e2b685a347d0f"
check, read, load = titles._check, titles._read, titles._load


def roster(ids):
    return titles._roster_hash(sorted(ids,key=int))


def digest(value):
    return sha256(titles._dump(value)).hexdigest()


def references(folder, ids):
    """The frozen exclusive-ID hashes bind the original historical exclusion audit."""
    report=load(read(folder/"counts.json",COUNTS))
    ledger=read(folder/"requests.jsonl",LEDGER)
    events=[load(line) for line in ledger.splitlines(keepends=True)]
    directory=titles._directory(folder/"pairs-private")
    check(len(ids)==55543 and roster(ids)==ROSTER and len(events)==12, "Incorrect membership")
    labels={}
    groups={}
    for s,row in zip(ORDER,events[1::2],strict=True):
        check(row["source"]==s and row["status"]==200 and row["phase"]=="success","Source order")
        records=load(read(directory/(s+".json"),row["projection"]))
        keys=ids.intersection(records)
        counts=report["sources"][s]["exclusive"]
        check(len(keys)==counts["distinct_pmids"] and roster(keys)==counts["roster_sha256"]
              and not keys.intersection(labels), "Shared or incorrect document")
        groups[s]=keys
        for k in keys:
            labels[k]=set(records[k]).intersection(CODES)
        for code in CODES:
            check(sum(code in labels[k] for k in keys)==counts["by_code"][code]>=200,"Label coverage")
    check(set(labels)==ids, "Missing documents")
    return labels,groups


def archive(name):
    return sha256(read(BASE/"titles"/name)).hexdigest()


def returned(folder, ids):
    post=titles._directory(folder/"post")
    plan_hash=archive("plan.json")
    plan=load(read(post/"plan.json",plan_hash))
    check(plan["mode"]=="post" and plan["endpoint"]==titles.ENDPOINT and plan["resultType"]=="lite"
          and plan["unicode"]==unicodedata.unidata_version and plan["n"]==len(ids)
          and plan["roster_sha256"]==ROSTER and plan["batch_size"]==1000
          and plan["exclusions"]==list(REASONS) and plan["pages"]==len(plan["requests"])==56,
          "Wrong title plan")
    for name in ("lock.json","first.json","summary.json"):
        read(post/name,archive(name))
    events=read(post/"requests.jsonl",archive("requests.jsonl")).splitlines(keepends=True)
    check(len(events)%2==0, "Unpaired attempt")
    directory=titles._directory(post/"pages-private")
    result={}
    page=attempt=0
    for r,s in zip(events[::2],events[1::2],strict=True):
        request,reply=load(r),load(s)
        batch=ids[1000*page:1000*(page+1)]
        attempt+=1
        check(request["phase"]=="request" and request["page"]==page and batch and
              request["request"]==plan["requests"][page]==titles._request_hash(batch)
              and request["attempt"]==attempt<=3 and request["plan"]==plan_hash and
              all(reply[k]==v for k,v in request.items() if k!="phase"), "Title request changed")
        if reply["phase"]=="failure":
            check(reply["retryable"] is True, "Invalid retry")
            continue
        file=load(read(directory/f"{page:04d}.json"))
        records=file["titles"]
        check(reply["phase"]=="success" and reply["status"]==200 and file["receipt"]==reply and
              digest(records)==reply["projection"] and records.keys()<=set(batch) and
              len(records)==reply["returned"]>0, "Invalid returned projection")
        result.update({pid:titles._normal(t) for pid,t in records.items()})
        page+=1
        attempt=0
    check(page==56 and not attempt and {p.name for p in directory.iterdir()}==
          {f"{j:04d}.json" for j in range(56)}, "Missing or extra title data")
    return result,load(read(post/"summary.json"))


def historical(cache):
    up=titles._directory(cache/"upclass-titles-validation")
    post=titles._directory(up/"post")
    plan=load(read(post/"plan.json",titles.PLAN))
    ids=load(read(up/"roster-private.json"))
    check(titles._roster_hash(ids)==titles.ROSTER,"Wrong previous archive")
    previous,mgi=titles._history(up,plan["sources"])
    all_names,_=titles._collect(post,ids,plan)
    other={titles._title_hash(t) for t in all_names.values() if t}
    check(len(other)==158103 and len(all_names)==158111, "Earlier projection")
    return previous,mgi,other


def screen(ids, names, history):
    counts=Counter(names.values())
    kept={}
    excluded={}
    for pid in ids:
        name=names.get(pid)
        key=titles._title_hash(name) if name else None
        flags=(pid not in names, pid in names and not name, *(key in h for h in history),
               bool(name) and counts[name]>1)
        reasons=[k for k,take in zip(REASONS,flags,strict=True) if take]
        if reasons:
            excluded[pid]=reasons
        else:
            kept[pid]=name
    return kept,dict(kept=list(kept),omitted=excluded)


def partition(sources, names):
    check(set(sources)==set(ORDER) and len(names)==len(set(names.values())) and
          all(names.values()), "Title collision or missing source")
    training,groups,by_source=[],[],{}
    source_labels=[]
    for source in ORDER:
        ids=sorted(sources[source].intersection(names),key=lambda pid:sha256(
            f"vf-biblio-v1|{source}|{pid}".encode("ascii")).digest())
        n=len(ids)*15//100
        size,remainder=divmod(len(ids)-n,150)
        check(n and size, "Insufficient source coverage")
        training.extend(ids[:n])
        for i in range(n,len(ids)-remainder,150):
            groups.append(ids[i:i+150])
            source_labels.append(source)
        by_source[source]=dict(eligible=len(ids),training=n,groups=size,remainder=remainder,
                               assignment_sha256=digest(ids))
    check(set(names)==set().union(*sources.values()).intersection(names) and
          sum(v["eligible"] for v in by_source.values())==len(names), "Incomplete partition")
    meta=dict(eligible=len(names),training=len(training),groups=len(groups),codes=list(CODES),
              group_size=150,pool_size=25,group_sources=source_labels,sources=by_source,
              train_sha256=digest(training),groups_sha256=digest(groups),titles_sha256=digest(names))
    return meta,training,groups


def prepare(folder):
    folder=Path(folder)
    path=titles._directory(folder/"go-titles-validation")
    private=titles._directory(path/"ids-private")
    ids=load(read(private/"roster.json"))
    check(type(ids) is list and len(set(ids))==len(ids)==55543 and ids==sorted(ids,key=int)
          and all(re.fullmatch("[1-9][0-9]{0,8}",k) for k in ids) and roster(ids)==ROSTER,"PMIDs")
    labels,sources=references(titles._directory(folder/"go-bibliography-validation"),set(ids))
    names,summary=returned(path,ids)
    accepted,local=screen(ids,names,historical(folder))
    check(titles._dump(local)==read(private/"exclusions.json") and digest(local)==summary["exclusions_sha256"]
          and roster(accepted)==summary["retained_sha256"] and len(accepted)==summary["retained"],
          "Title exclusion disagreement")
    meta,training,groups=partition(sources,accepted)
    for source,info in meta["sources"].items():
        check(info["eligible"]==summary["sources"][source]["retained"],"Source counts changed")
    active={k:labels[k] for k in accepted}
    meta["labels_sha256"]=digest({k:sorted(v) for k,v in active.items()})
    check(meta["groups"]>=300,"Insufficient document groups")
    source_of={pid:s for s,keys in sources.items() for pid in keys if pid in accepted}
    meta["split_check"]=check_operator_split.verify(meta,training,groups,accepted,active,source_of)
    return meta,training,groups,accepted,active
