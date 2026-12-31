"""Build randomized citation panels from placement quotas without ranking the options."""
from catalogue import need, pack, sha
import placement as p

CONTEXT="citation-panel-v1"
WIDTH=12


def keys(seed,purpose,*address):
    need(type(seed) is bytes and len(seed)==32)
    prefix=[CONTEXT,seed.hex(),purpose,*address]
    return lambda n:sha(pack([*prefix,n]))


def review(seed,row,links,n):
    position=row["slot"]
    titles=row["titles"]
    questions=row["contexts"]
    need(type(n) is int and 1<=n<=min(len(questions),p.LIMIT))
    need(titles==sorted(set(titles)) and WIDTH<=len(titles)<=200)
    need(questions==sorted(set(questions)) and all(type(i) is int and 0<=i<len(links) for i in questions))
    need(all(links[i][1] in titles for i in questions))
    selected=sorted(questions,key=keys(seed,"context",position))[:n]
    pinned={links[i][1] for i in selected}
    need(len(pinned)==n)
    draw=sorted(set(titles)-pinned,key=keys(seed,"background",position))[:WIDTH-n]
    panel=pinned.union(draw)
    need(len(panel)==WIDTH)
    out=[]
    for i in selected:
        options=sorted(panel,key=keys(seed,"candidate",position,i))
        out.append((position,i,options,options.index(links[i][1])))
    return out


def role(seed,group,k,label,source,entries):
    need(group in p.GROUPS and label in p.ROLES)
    results=[]
    for slot,count in entries:
        row,links=source[slot]
        need(row["group"]==group and row["slot"]==slot)
        results.extend(review(seed,row,links,count))
    need(len({key[:2] for key in results})==len(results))
    if label=="held":
        need(len(entries)==1 and 1<=len(results)<=p.ENDPOINT)
    else:
        need(len(results)==p.WIDTH[p.ROLES.index(label)])
    order=keys(seed,"order",group,k,label)
    return sorted(results,key=lambda q:order(q[:2]))


def select(schedule,stage,seed,source):
    need(stage in ("support","endpoint") and set(schedule)==set(p.GROUPS))
    batches={}
    seen=set()
    for group in p.GROUPS:
        split=schedule[group]
        entries=split["histories"] if stage=="support" else [{"held":[v]} for v in split["held"]]
        roles=p.ROLES[:2] if stage=="support" else ("held",)
        need(len(entries)>=2)
        rows=[]
        for k,entry in enumerate(entries):
            need(set(entry)==set(roles))
            item={}
            for label in roles:
                for slot,n in entry[label]:
                    need(slot in source and slot not in seen)
                    seen.add(slot)
                item[label]=role(seed,group,k,label,source,entry[label])
            rows.append(item)
        batches[group]=rows
    need(seen==set(source))
    return batches


def check(rows,stage):
    need(type(rows) is dict and set(rows)==set(p.GROUPS))
    total=0
    need(stage in ("support","endpoint"))
    support=stage=="support"
    labels=p.ROLES[:2] if support else ("held",)
    for items in rows.values():
        need(type(items) is list and 2<=len(items)<=(64 if support else 171))
        for item in items:
            need(type(item) is dict and set(item)==set(labels))
            for i,label in enumerate(labels):
                questions=item[label]
                need(type(questions) is list)
                need(len(questions)==p.WIDTH[i] if support else 1<=len(questions)<=p.ENDPOINT)
                for choice in questions:
                    need(type(choice) is list and len(choice)==2)
                    target,options=choice
                    need(type(target) is int and 0<=target<WIDTH)
                    need(type(options) is list and len(options)==WIDTH)
                    need(all(type(v) is list and len(v)==WIDTH for v in options))
                    for col in zip(*options,strict=True):
                        need(all(type(x) is int and 0<=x<=1000000 for x in col))
                        need(max(col) in (0,1000000))
                    total+=1
    return total
