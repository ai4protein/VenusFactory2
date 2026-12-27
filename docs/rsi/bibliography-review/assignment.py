"""Assign identity-screened journal clusters without ranking or evaluating a paper."""
from collections import defaultdict
import json, sys

import chronology as screen
import visible
from tally import ROOT, need, digest, wire, protect
from review_index import PRIVATE, DEVELOPMENT, priority


PUBLIC = ROOT/"assignment.json"
SCHEDULE = PRIVATE/"assignment.json"


def order(prefix, values):
    return digest((prefix+"/".join(sorted(values))).encode("ascii"))


def partition(year, journals):
    need(year in DEVELOPMENT, "year")
    held = []
    if year==2012:
        held = sorted(journals,key=lambda j:order("calibration-v1/",[j]))[:len(journals)//4]
    elif year==2020:
        held = sorted(journals,key=lambda j:order("diagnostic-v1/",[j]))[:len(journals)//3]
    kept = set(journals)-set(held)
    return ({j:journals[j] for j in kept},{j:journals[j] for j in held})


def block(journals):
    r = min(5,len(journals)//16)
    buckets = [[] for _ in range(16*r)]
    size = [0]*len(buckets)
    if r:
        for j in sorted(journals, key=lambda k:(-len(journals[k]),k)):
            b = min(range(len(size)), key=lambda k:(size[k],k))
            buckets[b].append(j)
            size[b] += len(journals[j])
    width = min(10,min(size,default=0))
    steps = []
    for js in sorted(buckets,key=lambda group:order("block-review-v1/",group)):
        ids = [i for j in js for i in journals[j]]
        steps.append(sorted(ids,key=lambda i:priority(str(i)))[:width])
    total = sum(map(len,journals.values()))
    used = len(steps)*width
    need(all(len(chunk)==width and width>0 for chunk in steps) and
         len({k for a in steps for k in a})==used,"block coverage")
    return steps,dict(eligible=total,used=used,excess=total-used,journals=len(journals),
                      repetitions=r,blocks=len(steps),width=width,assignment=digest(wire(steps)))


def schedule(selected):
    panels = {}
    flow = {}
    for y in DEVELOPMENT:
        journals = defaultdict(list)
        for r in selected[y]:
            journals[r.journal].append(r.key)
        active,reserved = partition(y,journals)
        panels[str(y)],flow[str(y)] = block(active)
        if y==2012:
            training = sorted((i for ids in reserved.values() for i in ids),key=lambda i:priority(str(i)))
            panels["fit"] = [training]
            flow["fit"] = dict(journals=len(reserved),used=len(training),assignment=digest(wire([training])))
        elif y==2020:
            panels["diagnostic"],flow["diagnostic"] = block(reserved)
        need(sum(len(v) for v in active.values())+sum(len(v) for v in reserved.values())==len(selected[y]),
             "year conservation")
    return panels,flow


def verify(selected, panels):
    rows = {x.key:x for y in DEVELOPMENT for x in selected[y]}
    assigned, observed, authors = set(), {}, {}
    for name, groups in panels.items():
        year = {"fit":2012,"diagnostic":2020}.get(name) or int(name)
        for n, block in enumerate(groups):
            for i in block:
                x = rows[i]
                need(i not in assigned and x.year==year,"shared review or wrong cohort")
                assigned.add(i)
                need(observed.setdefault(x.journal,(name,n))==(name,n),"shared journal")
                for a in x.authors:
                    need(authors.setdefault(a,x.journal)==x.journal,"shared author key")
    return dict(used=len(assigned),venues=len(observed),author_keys=len(authors))


def apply(result,record):
    selected, flow, graph, opened, mask = result
    panels, use = schedule(selected)
    audit = verify(selected,panels)
    groups = {str(y):[r.key for r in selected[y]] for y in screen.SOURCES}
    view = dict(sources=groups, panels=panels)
    summary = dict(protocol=screen.PLAN, first=digest(screen.FIRST.read_bytes()),
                   questions=digest(visible.PUBLIC.read_bytes()), assignment=digest(wire(view)),
                   identity=flow, schedule=use, checks=audit)
    if record:
        protect(PUBLIC,wire(summary))
        protect(SCHEDULE,wire(view))
    need(SCHEDULE.read_bytes()==wire(view) and PUBLIC.read_bytes()==wire(summary), "assignment drift")
    print({k:(v["used"],v["journals"],v.get("repetitions")) for k,v in use.items()})
    return view


if __name__=="__main__":
    need(sys.argv[1:] in (["--record"],["--verify"]), "mode")
    apply(visible.execute(screen.historical(),False),sys.argv[1]=="--record")
