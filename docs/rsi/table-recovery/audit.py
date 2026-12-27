"""Independent retrieval integrity check and more restrictive development analysis."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
import json
from pathlib import Path
import re
import sys
import threading
import traceback
from xml.etree import ElementTree as ET

import screen
from screen import sha,pack,need,ROOT
from report import report
import passages as p

COMPACT=re.compile(r"\b(?:tables?|tbl|tabs?|figs?|figures?)(?=[\W\d_]|[s]?\d|$)",re.I)
CONTINUE=re.compile(r"^\s*(?:[,;:/\-\u2013\u2014]\s*|(?:and|or|to)\s+)?(?:[sS]?\d|[ivxIVX]+\b)")
HIDDEN=(p.DROP-{"xref"})|{"table","table-wrap-group","caption","ref-list","sub-article","app"}
WRITES=threading.Lock()


def remove_nested(parent):
    for child in list(parent):
        if child.tag in HIDDEN:
            for ref in child.iter("xref"):
                if ref.get("ref-type")=="table":
                    ref.set("ref-type","excluded")
        elif child.tag!="xref":
            remove_nested(child)


def strict(raw,article):
    initial=p.parse(raw,article)
    if initial[0] not in {"used","too_few_targets"}:
        return initial
    doc=ET.fromstring(raw)
    body=doc.find("body")
    for node in p.nodes(body,"table-wrap"):
        if not any(p.words(p.scrub(td)) or p.numbers(p.scrub(td))
                   for td in node.findall("table//td")):
            return "empty_cells",Counter(),None
    for sec in body.iter("sec"):
        s=" ".join(re.findall("[a-z]+",p.scrub(sec.find("title"))))
        title=sec.find("title")
        if s=="results and interpretation" and sec.get("sec-type","").lower()!="results":
            title.clear()
    for para in p.nodes(body,"p"):
        remove_nested(para)
        refs=[r for r in para.iter("xref") if r.get("ref-type")=="table"]
        if COMPACT.search(p.scrub(para)) or any(CONTINUE.match(r.tail or "") for r in refs):
            for ref in refs:
                ref.set("ref-type","excluded")
    return p.parse(ET.tostring(doc,encoding="utf-8"),article)


def log(event,**kw):
    with WRITES,(ROOT/"audit_requests.jsonl").open("ab") as f:
        f.write(pack(dict(utc=datetime.now(timezone.utc).isoformat(),event=event,**kw)))


def check(i,item,digest):
    if digest is None:
        return ("unavailable",{},None),("unavailable",{},None)
    article,journal=item
    raw=screen.fetch(article+"/fullTextXML",i)
    need(sha(raw)==digest)
    try:
        first=p.parse(raw,article)
    except ET.ParseError:
        return ("malformed",{},None),("malformed",{},None)
    return first,strict(raw,article)


def record(inputs,results):
    docs=[]
    group={}
    reasons=Counter()
    paras=Counter()
    for item,(reason,counts,data) in zip(inputs,results,strict=True):
        reasons[reason]+=1
        paras.update(counts)
        if data:
            j=group.setdefault(item[1],len(group))
            docs.append(dict(j=j,**data))
    return dict(articles=dict(reasons),documents=docs,paragraphs=dict(paras))


def run(pin,design,code):
    need(sha((ROOT/"AUDIT.md").read_bytes())==design and sha(Path(__file__).read_bytes())==code)
    raw=(ROOT/"screen.json").read_bytes()
    need(sha(raw)==pin)
    original=json.loads(raw)
    need(all(sha((ROOT/k).read_bytes())==v for k,v in original["sources"].items()))
    with (ROOT/"audit.reserved").open("xb") as f:
        f.write(pack(dict(screen=pin,protocol=design,code=code)))
    prior=[json.loads(q) for q in (ROOT/"fetch.jsonl").read_bytes().splitlines()]
    need(prior[-1]["event"]=="sealed" and prior[-1]["digest"]==pin)
    ref={r["label"]:r["digest"] for r in prior if r["event"]=="success" and type(r["label"]) is int}
    need(len(ref)==256-original["articles"].get("unavailable",0))
    screen.log=log
    inputs,meta=screen.roster("recheck")
    need(meta==original["search"])
    old=[]
    new=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs=[pool.submit(check,i,item,ref.get(i)) for i,item in enumerate(inputs)]
        for i,f in enumerate(jobs,1):
            a,b=f.result()
            old.append(a)
            new.append(b)
            if i%64==0:
                print("verified",i,flush=True)
    baseline=record(inputs,old)
    need(all(v==original[k] for k,v in baseline.items()))
    delta=Counter()
    for (_,_,a),(_,_,b) in zip(old,new,strict=True):
        delta["excluded_both" if not a and not b else "lost" if not b else "added" if not a
              else "unchanged" if a==b else "changed"]+=1
    attempts=Counter(json.loads(v)["event"] for v in (ROOT/"audit_requests.jsonl").read_bytes().splitlines())
    export=dict(screen=pin,protocol=design,code=code,matches=len(ref),events=dict(attempts),
                changes=dict(delta),**record(inputs,new))
    raw=pack(export)
    with (ROOT/"sensitivity.json").open("xb") as f:
        f.write(raw)
    log("sealed",digest=sha(raw))
    print("AUDITED",sha(raw),delta,attempts)
    result=report(export)
    print(result["n"],result["journals"],result["checks"],result["scores"],result["pairs"]["caption_number"])


if __name__=="__main__":
    try:
        run(*sys.argv[1:])
    except BaseException as exc:
        frames=[v.lineno for v in traceback.extract_tb(exc.__traceback__)]
        log("abort",kind=type(exc).__name__,frames=frames)
        print(type(exc).__name__,frames)
        raise SystemExit(1) from None
