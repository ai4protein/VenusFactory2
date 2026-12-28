"""Diagnose all adjacent program revisions on the common calibration roster."""

from collections import defaultdict
from functools import lru_cache
from fractions import Fraction
import json
import sys

from rounds import HERE, ARMS, Program, act, average, hits, load, need, pack, save
from late_credit import summarize


def panel_values(panel,p):
    def item(t):
        decision = act(p,t,audit=True)
        pair = tuple(sorted(decision.pair()))
        return decision.action,pair,hits(pair,t[-1][1])
    return [[item(t) for t in journal] for journal in panel]


def contrast(a,b,c,d):
    """Order old/old, new/old, old/new and new/new. Exact within journals."""
    mix = ((b-a)+(d-c))/2
    gate = ((c-a)+(d-b))/2
    need(mix+gate==d-a)
    return (a,b,c,d,d-a,mix,gate,d-b-c+a)


def transition(left,right,lookup):
    before = left.export()
    after = right.export()
    versions = (left,Program(dict(mix=after["mix"],gate=before["gate"])),
                Program(dict(mix=before["mix"],gate=after["gate"])),right)
    component = []
    counts = defaultdict(lambda:[0]*6)
    sizes = []
    for row in zip(*map(lookup,versions),strict=True):
        n = len(row[0])
        need(all(len(g)==n and n for g in row))
        sizes.append(n)
        component.append(contrast(*(average([entry[2] for entry in g]) for g in row)))
        for (a,p,y),(b,q,z) in zip(row[0],row[-1],strict=True):
            delta = z-y
            need(p!=q or delta==0)
            changes = (1,int(p!=q),int(delta>0),int(delta<0),delta,Fraction(delta,n))
            key = a+"-"+b
            counts[key] = [u+v for u,v in zip(counts[key],changes,strict=True)]
    names = ("start","mixture_only","gate_only","end","change","mixture","gate","interaction")
    result = dict(zip(names,(average(v) for v in zip(*component,strict=True)),strict=True))
    need(sum(t[-1] for t in counts.values())==len(sizes)*result["change"])
    effects = [item[4] for item in component]
    sections = {k:dict(episodes=n,changed=changed,better=w,worse=l,net=net,
                       contribution=float(weighted/len(sizes)))
                for k,(n,changed,w,l,net,weighted) in counts.items()}
    return dict(means={k:float(x) for k,x in result.items()},actions=sections,
                changed=sum(t[1] for t in counts.values()),higher=sum(d>0 for d in effects),
                lower=sum(d<0 for d in effects),tied=effects.count(0),
                per_journal=[[str(x) for x in item] for item in component])


def profile(frozen,panel,results):
    @lru_cache(None)
    def lookup(p):
        return panel_values(panel,p)
    paths = []
    for record,report in zip(frozen["lines"],results["lines"],strict=True):
        need(all(record[k]==report[k] for k in ("line","arm")))
        programs = list(map(Program,record["programs"]))
        steps = []
        for g,(past,current) in enumerate(zip(programs,programs[1:])):
            data = transition(past,current,lookup)
            move = report["changes"][g]
            need(data["changed"]==move.get("changed_pairs",0))
            need(data["means"]["change"]==move.get("change",0))
            need(data["means"]["end"]==report["metrics"][g+1]["yield"])
            steps.append(data)
        paths.append(dict(arm=record["arm"],line=record["line"],steps=steps))
    totals = {}
    for arm in ARMS:
        totals[arm] = []
        for g in range(4):
            lines = [p["steps"][g] for p in paths if p["arm"]==arm]
            need(len(lines)==3)
            summary = {k:sum(t["means"][k] for t in lines)/3 for k in lines[0]["means"]}
            summary.update({k:sum(s[k] for row in lines for s in row["actions"].values())
                            for k in ("better","worse","changed","net")})
            totals[arm].append(summary)
    return dict(paths=paths,summary=totals)


def main(create):
    read = lambda k:json.loads((HERE/k).read_bytes())
    frozen,results = read("programs.json"),read("results.json")
    feedback = list(map(json.loads,(HERE/"feedback.jsonl").read_bytes().splitlines()))
    pin = (json.loads((HERE/"calibration.jsonl").read_bytes().splitlines()[-1]))["sha256"]
    report = profile(frozen,load("calibration",pin),results)
    credit = summarize(frozen,feedback,results)
    for name,record in (("transitions.json",report),("credit.json",credit)):
        path = HERE/name
        if create:
            save(path,record)
        need(path.read_bytes()==pack(record))
    for r in report["summary"]["linked"]:
        print(r)


if __name__=="__main__":
    need(sys.argv[1:] in ([],["--create"]))
    main(bool(sys.argv[1:]))
