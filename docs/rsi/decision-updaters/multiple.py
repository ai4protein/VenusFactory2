"""Re-project only the verified leaves. Keep the failed single-identifier manifest."""
from collections import Counter, defaultdict
import json
import re
import sys
import traceback

import intake as base
from intake import HERE, audit, digest, hashed, need, pack, save

NEW = HERE/"identifiers.jsonl"
PREVIOUS = "526cee18f7b12c239a763c2234267e0601299809c9442196204d7aa220f47017"


def write(item):
    audit(item,ledger=NEW)


def identifiers(text):
    chunks = [v for v in text.split(";") if v.strip()]
    keys = sorted({re.sub("[^a-z0-9]","",v.lower()) for v in chunks})
    if not keys or not all(re.fullmatch("[0-9]{7}[0-9x]",key) for key in keys):
        return []
    return keys


def project(item,span):
    old,_ = base.reduce_row(item,span)
    parts = identifiers(item.get("journalIssn") or "")
    corrected,payload = base.reduce_row(dict(item,journalIssn=parts[0] if parts else ""),span)
    aliases = [hashed("adapt-issn/"+v) for v in parts]
    need(corrected["j"]==(aliases[0] if aliases else ""))
    return [old,aliases,payload]


def parse(raw,span):
    obj = json.loads(raw)
    need(not obj.get("error") and not obj.get("errorMessage"))
    total = obj["hitCount"]
    need(type(total) is int and 0<=total<=base.SIZE)
    items = obj["resultList"].get("result",[])
    need(type(items) is list and len(items)==total)
    return dict(total=total,rows=[project(item,span) for item in items])


def leaves():
    raw = base.LEDGER.read_bytes()
    need(digest(raw)==PREVIOUS)
    rows = list(map(json.loads,raw.splitlines()))
    found = base.paired(rows)
    result = []
    def read(span,index):
        entry = found[index-1]
        need(entry["page"]==index and entry["request"]==hashed(base.url(span)))
        if entry["total"]<=base.SIZE:
            result.append((span,entry))
        return entry["total"]
    need(base.walk(read)==len(found)==rows[-1]["slices"] and rows[-1]["stage"]=="complete")
    return result


def verify(original,block):
    need(block["total"]==original["total"]==len(block["rows"]))
    a = Counter(pack(row) for row,_ in original["rows"])
    b = Counter(pack(row) for row,_,_ in block["rows"])
    need(a==b)


def resolve(data):
    links = defaultdict(set)
    for _,keys,_ in data:
        for alias in keys:
            links[alias].add(keys[0])
    conflicts = {j for owners in links.values() if len(owners)>1 for j in owners}
    clean,owners = [],{}
    for old,keys,payload in data:
        j = keys[0] if keys else ""
        row = dict(old,j=j,ok=old["ok"] and j not in conflicts)
        if j not in conflicts:
            for alias in keys:
                need(owners.setdefault(alias,j)==j)
        if base.part(row)>4:
            payload = None
        clean.append((row,payload))
    return clean,len(conflicts)


def cache():
    return base.cache().parent/"decision-updater-issn"


def receipts(log):
    """Keep assembled pages distinct from actual HTTP responses."""
    chunks,regular = [],[]
    ordinal = 0
    for item in log:
        if item["stage"]!="assembled":
            regular.append(item)
            continue
        import recover
        chunks.extend(base.paired(regular))
        ordinal += 1
        need(item["ordinal"]==ordinal and item["page"]==len(chunks)+1)
        recover.trigger(regular,item["page"],item["request"])
        recover.receipt(item,list(map(json.loads,recover.CHILDREN.read_bytes().splitlines())))
        chunks.append(item)
        regular = []
    chunks.extend(base.paired(regular))
    need([r["page"] for r in chunks]==list(range(1,len(chunks)+1)))
    if ordinal and log[-1]["stage"]=="complete":
        need(len(base.paired(list(map(json.loads,recover.CHILDREN.read_bytes().splitlines()))))==ordinal*2)
    return chunks


def retrieve(live=False):
    log = list(map(json.loads,NEW.read_bytes().splitlines())) if NEW.exists() else []
    chunks = receipts(log)
    finished = [e for e in log if e["stage"]=="complete"]
    need(len(finished)==int(not live))
    spans = leaves()
    need(len(chunks)<=len(spans))
    folder = cache()
    if live:
        folder.mkdir(exist_ok=True)
        opener = base.build_opener(base.Direct())
    data = []
    for n,(span,prior) in enumerate(spans,1):
        orig = (base.cache()/f"slice-{prior['page']}.json").read_bytes()
        need(prior["digest"]==digest(orig))
        dest = folder/f"leaf-{n}.json"
        meta = dict(stage="slice",page=n,previous=prior["page"],request=prior["request"])
        if n<=len(chunks):
            receipt = chunks[n-1]
            need(all(receipt[k]==meta[k] for k in ("page","previous","request")))
            if receipt["stage"]=="assembled":
                import recover
                recover.reconstruct(receipt,folder)
            raw = dest.read_bytes()
            need(receipt["digest"]==digest(raw) and receipt["total"]==prior["total"])
            block = json.loads(raw)
            verify(json.loads(orig),block)
        else:
            need(live and not dest.exists())
            block = base.fetch(opener,span,n,log=write,parser=parse)
            verify(json.loads(orig),block)
            write(dict(meta,state="ok",digest=save(dest,block),total=block["total"]))
        data.extend(block["rows"])
    need(len(data)==base.EXPECTED)
    clean,conflicts = resolve(data)
    rows = [v[0] for v in clean]
    train,dev = base.assign(rows)
    from check_roster import check
    check(rows,train,dev)
    result = dict(stage="complete",state="ok",records=len(rows),slices=len(spans),
                  multiplicity=dict(Counter(str(len(aliases)) for _,aliases,_ in data)),
                  conflicting=conflicts,training=len(train),groups=len(dev),
                  later=sum(map(len,dev.values())),eligible=sum(len(g)>=16 for g in dev.values()),
                  roster=digest(pack([train,dev])))
    if live:
        write(result)
        print(pack(result).decode())
    else:
        need(len(chunks)==len(spans) and all(finished[0][k]==v for k,v in result.items()))
    return clean,train,dev


if __name__=="__main__":
    need(sys.argv[1:]==["--collect"])
    try:
        retrieve(True)
    except Exception as exc:
        info = dict(stage="stopped",state="failed",kind=type(exc).__name__,
                    lines=[fr.lineno for fr in traceback.extract_tb(exc.__traceback__) if fr.filename==__file__])
        write(info)
        print(info)
        raise SystemExit(1)
