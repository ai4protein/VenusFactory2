"""Reconstruct the anonymous window sums needed for rule evaluation."""
import json
from collections import Counter
from pathlib import Path
from hashlib import sha256
import sys

import diagnostics
import effects
import gate

ROOT=Path(__file__).resolve().parent
need=gate.need


def digest(value):
    return sha256(value).hexdigest()


def pack(obj):
    return (json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def compress(pair):
    """Only the difference of the two loss sums enters any feature."""
    gate.validate(pair)
    left,right=pair
    return [left[0],left[1],right[0],right[1],left[2]-right[2]]


def expand(record):
    need(type(record) is list and len(record)==5 and all(type(x) is int for x in record))
    a,b,c,d,z=record
    pair=[[a,b,max(0,z)],[c,d,max(0,-z)]]
    gate.validate(pair)
    need(compress(pair)==record)
    return pair


def transform(rows,fn):
    need(len(rows)>0)
    result=[]
    for journal in rows:
        need(len(journal)==3)
        item=[]
        for pair in journal:
            need(len(pair)==3)
            item.append([fn(w) for w in pair])
        result.append(item)
    return result


def restore(block):
    groups=block["groups"]
    rows=transform(block["sums"],expand)
    need(len(groups)==len(rows))
    count=0
    for g in groups:
        need(type(g) is int and 0<=g<=count)
        count+=int(g==count)
    return groups,rows


def check_sampling(blocks):
    need(len(blocks)==4)
    ns=list(map(lambda b:len(b[0]),blocks))
    need(min(ns[:3])>=12 and sum(ns[:3])>=45 and ns[3]>=40 and len(set(blocks[3][0]))>=25)


def reconstruct(blocks,events):
    events=iter(events)
    valid=[]
    lines=[{} for _ in range(3)]
    def check(i,g,arm,request,old):
        rec=next(events)
        case="line-"+str(i+1)+"-g"+str(g)+("-"+arm if arm else "")
        need(rec["case"]==case and digest(request.encode())==rec["request"])
        if rec["status"]=="valid":
            need(rec["rule"]==list(gate.policy(*rec["rule"])))
            if not g:
                valid.append(i)
            return rec["rule"]
        need(rec["status"] in ("invalid_expression","failed_delivery") and rec["rule"] is None)
        return old
    for i,line in enumerate(lines):
        line["g0"]=check(i,0,None,gate.prompt(),list(gate.BASELINES["never"]))
    for g,(_,rows) in enumerate(blocks,1):
        for step in range(2):
            for i,line in enumerate(lines):
                arm=("linked","rotated")[(step+i+g-1)%2]
                prev=line["g0" if g==1 else "g"+str(g-1)+"_"+arm]
                old=prev
                if i in valid:
                    request=gate.prompt(prev,gate.feedback(rows,prev,arm=="rotated"))
                    old=check(i,g,arm,request,prev)
                line["g"+str(g)+"_"+arm]=old
    need(next(events,None) is None)
    return dict(valid=valid,trajectories=lines)


def numerical(data,draws=20000):
    need(data["plan"]==digest((ROOT/"PLAN.md").read_bytes()))
    blocks=list(map(restore,data["panels"]))
    check_sampling(blocks)
    paths=reconstruct(blocks[:3],data["revisions"])
    keys,rows=blocks[-1]
    n=Counter(keys)
    score={}
    parts={}
    for name in ("primary","isolated"):
        sel=[i for i,k in enumerate(keys) if name=="primary" or n[k]==1]
        sub=[rows[i] for i in sel]
        score[name]=effects.report(sub,[keys[i] for i in sel],**paths,draws=draws)
        if sel:
            parts[name]=diagnostics.diagnostics(sub,paths["trajectories"],score[name])
    return score,parts


def sources(files):
    names={"gate.py","diagnostics.py","independent.py","effects.py","DIAGNOSTICS.md","portable.py"}
    need(type(files) is dict and set(files)==names)
    for name,h in files.items():
        need(digest((ROOT/name).read_bytes())==h)


def main(pin):
    need(len(pin)==64 and not set(pin)-set("0123456789abcdef"))
    raw=(ROOT/"study.json").read_bytes()
    need(digest(raw)==pin)
    data=json.loads(raw)
    sources(data["sources"])
    score,changes=numerical(data)
    want=(ROOT/"analysis.json").read_bytes()
    need(pack(dict(tables=score,changes=changes))==want)
    print("Verified",len(data["revisions"]),"decisions and revisions")
    print(score["primary"]["journals"],"journals",score["primary"]["components"],"components")
    print({k:round(v["per100"],4) for k,v in score["primary"]["tables"].items()})
    print(digest(want))


if __name__=="__main__":
    main(*sys.argv[1:])
