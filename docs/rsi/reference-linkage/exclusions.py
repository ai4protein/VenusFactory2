"""Cross-check candidate and source aliases against whole pre-existing inventories."""
from collections import Counter
import json

import admission as a
import abstracts
import catalogue as c
import frame
import identity_scan as scan
import reading
from catalogue import need, pack, read, sha


def reference_keys(records):
    tags=set()
    numbers=set()
    for row in records:
        if row["state"]!="parsed":
            continue
        tags.update(row["source"]["keys"])
        for obj in row["refs"]:
            tags.update(obj["keys"])
            numbers.update(obj["numbers"])
    return tags,numbers


def probes(tags,numbers):
    ids=sorted(numbers)
    need(ids and all(x.isdecimal() and int(x)>0 for x in ids))
    # The historical reader intersects three independent columns. It requires
    # a known MED number on every input line, including title-only probes.
    out=[dict(i=i,d=None,t=None) for i in ids]
    for prefix in ("d","t"):
        for tag in sorted(x for x in tags if x[0]==prefix):
            row=dict(i=ids[0],d=None,t=None)
            row[prefix]=tag[1:]
            out.append(row)
    return out


def earlier_hits(tags,numbers,tables,structured):
    med={x for x in numbers if x in structured or x in tables["numbers"] or
         reading.key(x) in tables["probes"] or reading.key(x) in tables["extra_med"]}
    found={"r"+reading.key("med/"+x) for x in med}
    lookups={"t":tables["titles"],"d":tables["dois"]|tables["extra_dois"],
             "a":tables["extra_ascii"],"p":tables["extra_pmc"],"r":set()}
    for alias in tags:
        if alias[1:] in tables["all_probes"] or alias[1:] in lookups[alias[0]]:
            found.add(alias)
    return found&tags


def initial():
    rows=frame.load(a.FRAME)
    need(sha(pack(rows))==json.loads(read(frame.REPORT))["identities_digest"])
    return {v for r in rows for v in reading.record_tags(r)}


def history(records,roster):
    tags,numbers=reference_keys(records)
    numbers.update(r["i"] for r in roster)
    tags.update(v for r in roster for v in reading.record_tags(r))
    index=a.earlier_catalogues(probes(tags,numbers))
    current=abstracts.verify(a.PUBMED)
    auxiliary=earlier_hits(tags,numbers,index,current)
    del index
    hits,authors,meta=scan.previous(tags)
    need(meta==json.loads(read(scan.REPORT))["index"])
    hits.update(earlier=auxiliary,original=tags&initial())
    return hits,authors


class Union:
    def __init__(self):
        self.parent={}

    def root(self,item):
        p=self.parent
        p.setdefault(item,item)
        while p[item]!=item:
            p[item]=p[p[item]]
            item=p[item]
        return item

    def join(self,values):
        names={self.root(t) for t in values}
        need(names)
        first=min(names)
        for name in names:
            self.parent[name]=first
        return first

    def touched(self,values):
        return {self.root(v) for v in values if v in self.parent}


def work_graph(records,sources):
    components=Union()
    for row in records:
        if row["state"]=="parsed":
            components.join(row["source"]["keys"])
            for target in row["refs"]:
                components.join(target["keys"])
    for doc in sources:
        components.join(reading.record_tags(doc))
    return components


def journal_graph(rows,records,pilot_serials):
    table=Union()
    for row,data in zip(rows,records,strict=True):
        names=["group/"+row["cluster"],*row["serials"]]
        if data["state"]=="parsed":
            names.extend(data["source"]["serials"])
        table.join(names)
    return [table.root("group/"+r["cluster"]) for r in rows],table.touched(pilot_serials)


def frequencies(graph,rows,records):
    targets=Counter()
    sources=Counter(graph.root("r"+reading.key("med/"+r["i"])) for r in rows)
    for data in records:
        if data["state"]=="parsed":
            targets.update(graph.root(r["keys"][0]) for r in data["refs"])
    return sources,targets


def flags(components,keys):
    marks={}
    for label,signatures in keys.items():
        for name in components.touched(signatures):
            marks.setdefault(name,set()).add(label)
    return marks


def shared(graph,marks,r,roles,active):
    root=graph.root(r["keys"][0])
    reasons=set(marks.get(root,()))
    if root in active:
        reasons.add("source")
    if roles[root]>1:
        reasons.add("shared")
    return reasons


SOURCE_ORDER=("source_duplicate","prior","pilot_venue","pilot_author","short","no_link")
TARGET_ORDER=("prior","source","shared")


def filter_records(rows,records,historical,history_names,pilots,universe):
    need(len(records)==len(rows))
    blocked,pilot_venues,pilot_names=pilots
    journals,excluded=journal_graph(rows,records,pilot_venues)
    graph=work_graph(records,universe)
    marks=flags(graph,dict(historical,pilot=blocked))
    active=graph.touched(v for r in universe for v in reading.record_tags(r))
    sources,targets=frequencies(graph,universe,records)
    result=[]
    stats={k:Counter() for k in ("source_flow","title_flow","source_flags","title_flags","history")}
    for i,(r,data,j) in enumerate(zip(rows,records,journals,strict=True)):
        if data["state"]!="parsed":
            stats["source_flow"]["not_parsed"]+=1
            continue
        source=data["source"]
        root=graph.root(source["keys"][0])
        need(sources[root]>=1)
        keep=[]
        for idx,ref in enumerate(data["refs"]):
            reasons=shared(graph,marks,ref,targets,active)
            stats["title_flags"].update(reasons)
            if reasons-{"source","shared"}:
                reasons.add("prior")
            state=next((k for k in TARGET_ORDER if k in reasons),"retained")
            stats["title_flow"][state]+=1
            if state=="retained":
                keep.append(idx)
        support=set(keep)
        anchors=[k for k,(_,target) in enumerate(data["links"]) if target in support]
        reasons=set()
        if sources[root]>1:
            reasons.add("source_duplicate")
        if flags_here:=marks.get(root):
            reasons.add("prior")
            stats["history"].update(flags_here)
        if j in excluded:
            reasons.add("pilot_venue")
        if not pilot_names.isdisjoint(source["authors"]):
            reasons.add("pilot_author")
        if len(keep)<12:
            reasons.add("short")
        if not anchors:
            reasons.add("no_link")
        stats["source_flags"].update(reasons)
        decision=next((k for k in SOURCE_ORDER if k in reasons),"retained")
        stats["source_flow"][decision]+=1
        if decision=="retained":
            result.append(dict(slot=i,venue=sha(j.encode()),group=r["stratum"],titles=keep,contexts=anchors,
                               authors=source["authors"],history=not history_names.isdisjoint(source["authors"])))
    need(sum(stats["source_flow"].values())==len(rows))
    need(sum(stats["title_flow"].values())==sum(targets.values()))
    need(len(result)==stats["source_flow"]["retained"])
    summary=dict(groups=len(set(journals)),selected=len(result),venues=len({v["venue"] for v in result}),
                 links=sum(len(v["contexts"]) for v in result),prior_authors=sum(v["history"] for v in result),
                 projection=sha(pack(result)),**stats)
    return result,summary
