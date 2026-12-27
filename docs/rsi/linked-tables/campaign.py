"""Fixed, score-blind sampling. Requires an explicit source lock and search digest."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import sys
import traceback

import links
from source import ROOT, YEARS, fetch, log, need, pack, roster, sha

FILES=("PLAN.md","source.py","links.py","campaign.py","support.py")
LIMIT=128
DEPTH=6


def select(pool):
    js=[j for j,v in pool.items() if min(map(len,v.values()))>=DEPTH]
    js.sort(key=lambda j:links.key("pilot-outlet-v1",*j))
    return [[sorted(pool[j][y],key=lambda p:links.key("pilot-paper-v1",p))[:DEPTH]
             for y in YEARS] for j in js[:LIMIT]]


def screen(job):
    i,lists=job
    why=Counter()
    paragraphs=Counter()
    rows=[]
    names=set()
    for t,papers in enumerate(lists):
        for rank,article in enumerate(papers):
            label=f"xml-{i}-{t}-{rank}"
            try:
                raw=fetch(article+"/fullTextXML",label)
            except Exception as exc:
                why["unavailable"]+=1
                log("unavailable",label=label,kind=type(exc).__name__)
                break
            try:
                reason,counts,result=links.parse(raw,article)
            except links.ET.ParseError:
                reason,counts,result="malformed",{},None
            why[reason]+=1
            paragraphs.update(counts)
            log("classified",label=label,reason=reason)
            if result:
                row,people=result
                if names & people:
                    return "overlap",why,paragraphs,None
                rows.append(row)
                names.update(people)
                break
        if len(rows)!=t+1:
            return "incomplete"+str(t),why,paragraphs,None
    return "complete",why,paragraphs,(rows,names)


def components(people):
    roots=list(range(len(people)))
    def root(i):
        while roots[i]!=i:
            i=roots[i]
        return i
    for i,names in enumerate(people):
        for j in range(i):
            if names & people[j]:
                a,b=root(i),root(j)
                roots[max(a,b)]=min(a,b)
    return [root(i) for i in range(len(roots))]


def acquire(sample):
    status=Counter()
    docs=Counter()
    paras=Counter()
    groups=[]
    authors=[]
    with ThreadPoolExecutor(max_workers=5) as pool:
        for i,(outcome,why,counts,result) in enumerate(pool.map(screen,enumerate(sample)),1):
            status[outcome]+=1
            docs.update(why)
            paras.update(counts)
            if result:
                rows,people=result
                groups.append(rows)
                authors.append(people)
            if i%16==0:
                print("outlets",i,"requests",sum(docs.values()),"complete",len(groups),flush=True)
    return dict(status=dict(status),documents=dict(docs),paragraphs=dict(paras),
                groups=groups,component=components(authors))


def request_counts(lines):
    stages={}
    errors=Counter()
    for data in lines:
        if data["event"] not in {"start","success","failed"}:
            continue
        label=data["label"]
        stage="xml" if str(label).startswith("xml-") else "search"
        stages.setdefault(stage,Counter())[data["event"]]+=1
        if data["event"]=="failed":
            errors[(stage,data["kind"],data["code"])]+=1
    for v in stages.values():
        need(v["start"]==v["success"]+v["failed"])
    return dict(events={k:dict(v) for k,v in stages.items()},
                failures=sorted([list(k)+[v] for k,v in errors.items()],key=str))


def main(pin,frame):
    actual={x:sha((ROOT/x).read_bytes()) for x in FILES}
    need(sha(pack(actual))==pin and re.fullmatch("[0-9a-f]{64}",frame))
    with (ROOT/"campaign.lock").open("xb") as f:
        f.write(pack(dict(sources=actual,frame=frame)))
    log("reserved",sources=actual,frame=frame)
    pool,summary=roster("verify")
    need(summary["digest"]==frame)
    sample=select(pool)
    print("selected",len(sample),summary,flush=True)
    need(len(sample)>0)
    collection=acquire(sample)
    trace=list(map(json.loads,(ROOT/"events.jsonl").read_bytes().splitlines()))
    first=max(i for i,x in enumerate(trace) if x["event"]=="reserved")
    record=dict(sources=actual,roster=summary,selected=len(sample),**collection,
                **request_counts(trace[first:]))
    need({x:sha((ROOT/x).read_bytes()) for x in FILES}==actual)
    raw=pack(record)
    with (ROOT/"observations.json").open("xb") as f:
        f.write(raw)
    log("sealed",digest=sha(raw))
    print("SEALED",sha(raw),record["status"],record["documents"],record["events"])


if __name__=="__main__":
    try:
        main(*sys.argv[1:])
    except BaseException as exc:
        frames=[q.lineno for q in traceback.extract_tb(exc.__traceback__)]
        log("abort",kind=type(exc).__name__,frames=frames)
        print(type(exc).__name__,frames,flush=True)
        raise SystemExit(1) from None
