"""Aggregate only. Coverage precedes prediction. Uses a separate acquisition log."""
from collections import Counter, defaultdict
from dataclasses import asdict
from pathlib import Path
import platform
import re
import sys
import traceback
import xml.etree.ElementTree as ET

import catalogue as c
from catalogue import need, sha, wire, text

PLAN = "400ec4550c1eb1567ada6eb64039b36f114a90b7383baf376d3fd1dd82b7fe08"
PARENT = "9d429c374222c3ab6b12a399be1fc2a7cc9d5ec1e42f7989330dd023dc34ed3e"
INVENTORY = "816d0b67123dcaf65e7410050a7c7dc3be615989e6e7c1390ece25982628acdc"
FAILED = "ee98cd2117140a8f9bf0dfc3392d73d71c6a2d9883d7285c39b60c221b2c0648"
PERIODS = ((3,4),(5,6))
MONTHS = (3,4,5,6)
MODELS = (55,65,75,0)
LEADING = r"^\s*[\[({]*\s*(?:\d+[.)\]:-]?\s*[\[({]*\s*)?"
END = r"\s*(?:[\])}:.\-\u2013\u2014\uff1a]|$)"
STEM = (r"(?:study\s+)?(?:aims?|background|objectives?|methods?|results?|conclusions?|"
        r"design|purpose|introduction|findings|discussion|materials?|interpretation|"
        r"patients?|main outcome measures?|significance|context|summary|key findings|"
        r"importance|data sources?|setting|implications|limitations?)")
GENERAL = re.compile(LEADING+STEM+r"(?:\s*(?:and|/|&)\s*"+STEM+r")?"+END,re.I)


def residue(part):
    value=text(part)
    if GENERAL.search(value):
        return True
    lab=" ".join(part.get("Label","").split()).strip(" :.")
    return bool(lab and re.search(LEADING+re.escape(lab)+END,value,re.I))


def dois(p):
    tags=p.findall('PubmedData/ArticleIdList/ArticleId[@IdType="doi"]')
    tags+=p.findall('MedlineCitation/Article/ELocationID[@EIdType="doi"]')
    return {text(i).casefold() for i in tags if text(i)}


def coordinates(length,spans):
    need(length>0 and 1<=len(spans)<=40)
    need(all(0<=a<b<=length for a,b in spans))
    need(all(u[1]<=v[0] for u,v in zip(spans,spans[1:])))
    return tuple((a+b,2*length) for a,b in spans)


def capture(flat,found,labels):
    # Extraction is record-local, with no labels passed to the feature map.
    xs=coordinates(len(flat),[(m.start(),m.end()) for m in found])
    return xs,labels


def parse(raw,ids,month):
    # The checked parser already validates IDs (including books) and rejects entities.
    rows=c.parse_rows(raw,ids,month,capture)
    result=[]
    for p,(marks,reason,item) in zip(ET.fromstring(raw),rows,strict=True):
        if p.tag=="PubmedArticle":
            ds=dois(p)
            marks=list(set(marks).union(("doi",c.token(d)) for d in ds))
            parts=p.findall("MedlineCitation/Article/Abstract/AbstractText")
            if reason=="kept":
                if len(ds)>1:
                    reason="conflicting_doi"
                elif any(map(residue,parts)):
                    reason="residual"
        result.append((marks,reason,item if reason=="kept" else None))
    return result


def windows(entries):
    chosen=[]
    for months in PERIODS:
        part=sorted((v for v in entries if v.month in months),key=lambda v:(v.month,v.day,v.rank))
        if len(part)<4:
            return (), "few"
        chosen.extend(part[:2]+part[-2:])
    days=[(v.month,v.day) for v in chosen]
    if any(days[i]>=days[i+1] for i in (1,3,5)):
        return (), "same_day"
    return tuple(chosen), "used"


def cohort(rows):
    counts=Counter(k for marks,_,_ in rows for k in set(marks))
    flow=Counter()
    bank=defaultdict(list)
    for marks,reason,item in rows:
        if any(counts[k]>1 for k in marks):
            reason="duplicate"
        flow[reason]+=1
        if reason=="kept":
            bank[item.journal].append(item)
    stages=Counter()
    data=[]
    source=[]
    for key,group in sorted(bank.items()):
        source.extend(asdict(v) for v in sorted(group,key=lambda v:(v.month,v.day,v.rank)))
        selected,why=windows(group)
        stages[why]+=1
        if selected:
            data.append(selected)
    need(len(rows)==sum(flow.values()) and len(source)==flow["kept"])
    need(sum(stages.values())==len(bank) and len(data)==stages["used"])
    digest=sha(wire(source))
    assignment=sha(wire([[v.rank for v in group] for group in data]))
    summary=dict(total=len(rows),records=dict(flow),journals=len(bank),status=dict(stages),
                 eligible=len(data)>=64,input=digest,assignment=assignment)
    return data,summary


def acquire():
    # These month and log overrides are local to this standalone process.
    c.MONTHS=MONTHS
    roster={m:c.find(m) for m in MONTHS}
    need(sum(map(len,roster.values()))==len(set().union(*roster.values())))
    checksum=sha(wire(roster))
    print("Roster",list(map(len,roster.values())),checksum,flush=True)
    rows=[]
    for month,items in roster.items():
        for start in range(0,len(items),150):
            ids=items[start:start+150]
            rows.extend(c.get("efetch",dict(id=",".join(ids),retmode="xml"),
                              lambda raw:parse(raw,ids,month)))
            if start%1500==0 or start+150>=len(items):
                print("Checked",month,start+len(ids),flush=True)
    need(roster=={m:c.find(m) for m in MONTHS})
    data,flow=cohort(rows)
    flow.update(membership=checksum,months=list(map(len,roster.values())))
    return data,flow


def predict(xs,center):
    # Compare the threshold and ties with integer coordinates.
    need(center in MODELS and xs)
    length=xs[0][1]
    need(all(den==length and 0<n<den for n,den in xs))
    if center==0:
        return -1,(0.0,)*len(xs)
    d=tuple(abs(100*n-center*length) for n,_ in xs)
    p=tuple(0.1+0.8*max(0,35*length-i)/(35*length) for i in d)
    return (d.index(min(d)) if 2*min(d)<=35*length else -1),p


def score(papers):
    need(len(papers)==2)
    yes=0
    # Number correct on positives, on negatives, abstentions and sum of article Brier.
    out=[[0,0,0,0.] for _ in MODELS]
    pairs=[(i,j) for i in range(len(MODELS)) for j in range(i+1,len(MODELS))]
    disagreement=[0]*len(pairs)
    for xs,labels in papers:
        need(len(labels)==len(xs) and all(y in (0,1) for y in labels))
        yes+=int(any(labels))
        actions=[]
        for col,center in zip(out,MODELS,strict=True):
            pos,probs=predict(xs,center)
            actions.append(pos)
            col[0]+=int(pos>=0 and labels[pos]==1)
            col[1]+=int(pos==-1 and not any(labels))
            col[2]+=int(pos==-1)
            col[3]+=sum((a-b)**2 for a,b in zip(probs,labels,strict=True))/len(xs)
        for k,(i,j) in enumerate(pairs):
            disagreement[k]+=int(actions[i]!=actions[j])
    for col in out:
        col[3]=round(col[3],12)
    return dict(positive=yes,by_method=out,disagree=disagreement)


def measure(data):
    need(len(data)>=64)
    return [[score([v.projection for v in group[i:i+2]]) for i in range(0,8,2)] for group in data]


def save(prefix,result):
    content=wire(result)
    pin=sha(content)
    p=Path(prefix+"-"+pin[:12]+".json")
    if p.exists():
        need(p.read_bytes()==content)
    else:
        with p.open("xb") as f:
            f.write(content)
    c.stamp(prefix,digest=pin)
    return pin


def main():
    c.LOG=Path("phase2.jsonl")
    code=sha(Path(__file__).read_bytes())
    c.stamp("start",plan=PLAN,code=code,python=platform.python_version())
    try:
        for name,pin in (("CAPACITY.md",c.PIN),("PILOT.md",PLAN),("catalogue.py",PARENT),
                         ("inventory.py",INVENTORY),("flow-ee98cd211714.json",FAILED)):
            need(sha(Path(name).read_bytes())==pin)
        data,flow=acquire()
        pin=save("coverage",dict(plan=PLAN,code=code,counts=flow))
        print("Coverage",pin,flow,flush=True)
        if flow["eligible"]:
            values=measure(data)
            pin=save("panels",dict(coverage=pin,models=MODELS,values=values))
            print("Panels",pin,len(values),flush=True)
        c.stamp("finish",eligible=flow["eligible"])
    except BaseException as exc:
        frames=[v.lineno for v in traceback.extract_tb(exc.__traceback__)]
        c.stamp("abort",kind=type(exc).__name__,stack=frames)
        print(type(exc).__name__,frames,flush=True)
        sys.exit(1)


if __name__=="__main__":
    main()
