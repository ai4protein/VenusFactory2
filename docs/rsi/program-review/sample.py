"""Strict range reconciliation and journal assignment for a new review study."""
from collections import Counter, defaultdict
import json
import re
import sys
import traceback

import survey
from survey import HERE, LO, HI, audit, date, digest, hashed, intake, need, pack, save, timedelta
from multiple import identifiers

LEDGER=HERE/"ranges.jsonl"
CACHE=HERE.parents[3]/"lag-validation"/"program-review-projections"
SIZE=1000
TOTAL=36109
FLAGS=("hasLabsLinks","hasDbCrossReferences")


def url(span):
    return survey.url(span,True)


def normalize(item,span):
    key=item.get("id")
    need(item.get("source")=="MED" and key==item.get("pmid",key)
         and type(key) is str and re.fullmatch("[1-9][0-9]{0,8}",key))
    t=" ".join(re.findall("[a-z0-9]+",(item.get("title") or "").lower()))
    alias=[hashed("judge-issn/"+v) for v in identifiers(item.get("journalIssn") or "")]
    doi=re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)","",
               (item.get("doi") or "").strip().casefold()).strip()
    pmc=(item.get("pmcid") or "").strip().casefold()
    p=intake.day(item.get("firstPublicationDate"))
    types=[item.get(k) for k in FLAGS]
    good=bool(str(span[0])<=p<=str(span[1]) and all(v in ("Y","N") for v in types))
    fields=dict(i=hashed(key),t=hashed(t),d=hashed(doi),c=hashed(pmc),p=p,ok=good,aliases=alias)
    return [fields,[intake.project(t)[0],[int(v=="Y") for v in types]] if good else None]


def parse(raw,span):
    data=json.loads(raw)
    need(not data.get("errorMessage") and not data.get("error"))
    total=data["hitCount"]
    need(type(total) is int and 0<=total<=TOTAL)
    items=data["resultList"].get("result",[])
    need(type(items) is list and len(items)==min(total,SIZE))
    return dict(total=total,rows=[] if total>SIZE else [normalize(r,span) for r in items])


def assign(rows):
    owners=defaultdict(set)
    for row in rows:
        for key in row["aliases"]:
            owners[key].add(row["aliases"][0])
    conflicts={j for source in owners.values() if len(source)>1 for j in source}
    repeat={k:Counter(r[k] for r in rows if r[k]) for k in "itdc"}
    train,groups=[],defaultdict(list)
    for r in rows:
        if not (r["i"] and r["t"] and r["p"] and r["ok"] and r["aliases"]):
            continue
        if any(repeat[k][r[k]]>1 for k in repeat):
            continue
        j=r["aliases"][0]
        if j in conflicts:
            continue
        if int(j,16)%8:
            groups[j].append((r["p"],hashed("judge-day/"+r["i"]),r["i"]))
        else:
            train.append(r["i"])
    training=sorted(train,key=lambda k:hashed("judge-train/"+k))
    journals={j:[v[2] for v in sorted(group)] for j,group in sorted(groups.items())}
    return training,journals,len(conflicts)


def quarters():
    for year in range(LO.year,HI.year+1):
        for m in (1,4,7,10):
            stop=date(year+int(m==10),1 if m==10 else m+3,1)
            yield (date(year,m,1),stop-timedelta(1))


def traverse(read):
    counter=0
    def visit(a,b):
        nonlocal counter
        counter+=1
        n=read((a,b),counter)
        if n is not None and n<=SIZE:
            return n
        need(a<b)
        mid=a+(b-a)//2
        found=visit(a,mid)+visit(mid+timedelta(1),b)
        need(n is None or n==found)
        return found
    need(sum(visit(*q) for q in quarters())==TOTAL)
    return counter


def verified(log):
    """Match each range with a complete request or four transport failures."""
    result=[]
    pending=[]
    for item in log:
        tag=item["stage"]
        if tag=="request":
            need(not pending or pending[-1]["state"]=="failed")
            need(item["attempt"]==len(pending)+1 and item["page"]==len(result)+1)
            need(item["state"] in ("ok","failed"))
            pending.append(item)
        elif tag in ("slice","divide"):
            need(pending and item["page"]==len(result)+1 and item["state"]=="ok")
            need(all(v["request"]==item["request"] for v in pending))
            if tag=="divide":
                need(len(pending)==4 and item["total"] is None)
                need(all(v["state"]=="failed" and
                         (v.get("http") in intake.TEMPORARY or "http" not in v) for v in pending))
            else:
                need(pending[-1]["state"]=="ok" and pending[-1]["http"]==200)
                need(item["total"]==pending[-1]["total"])
            result.append(item)
            pending=[]
        elif tag=="stopped":
            need(item["state"]=="failed" and not any(v["state"]=="ok" for v in pending))
            pending=[]
        else:
            need(tag=="complete" and not pending and item is log[-1])
    need(not pending)
    return result


def replay(log):
    chunks=verified(log)
    def read(span,n):
        receipt=chunks[n-1]
        need(receipt["request"]==hashed(url(span)))
        return receipt["total"]
    end=log[-1]
    need(traverse(read)==len(chunks)==end["slices"] and end["records"]==TOTAL)
    need(end["stage"]=="complete" and end["state"]=="ok")
    return end


def write(record):
    audit(record,ledger=LEDGER)


def read_log():
    return list(map(json.loads,LEDGER.read_bytes().splitlines())) if LEDGER.exists() else []


def retrieve(live=False):
    log=read_log()
    need(sum(item["stage"]=="complete" for item in log)==int(not live))
    chunks=verified(log)
    if live:
        CACHE.mkdir(exist_ok=True)
        opener=intake.build_opener(intake.Direct())
    data=[]
    def read(span,n):
        dest=CACHE/f"range-{n}.json"
        key=hashed(url(span))
        if n<=len(chunks):
            receipt=chunks[n-1]
            need(receipt["request"]==key)
            if receipt["stage"]=="divide":
                return None
            raw=dest.read_bytes()
            need(digest(raw)==receipt["digest"])
            block=json.loads(raw)
            need(block["total"]==receipt["total"])
        else:
            need(live and not dest.exists())
            meta=dict(page=n,state="ok",request=key)
            old=intake.url
            try:
                intake.url=url
                block=intake.fetch(opener,span,n,log=write,parser=parse)
            except RuntimeError:
                last=read_log()[-4:]
                if not (span[0]<span[1] and len(last)==4 and all(
                        r["stage"]=="request" and r["state"]=="failed" and r["request"]==key and
                        r["attempt"]==i and (r.get("http") in intake.TEMPORARY or "http" not in r)
                        for i,r in enumerate(last,1))):
                    raise
                write(dict(meta,stage="divide",total=None))
                return None
            finally:
                intake.url=old
            write(dict(meta,stage="slice",digest=save(dest,block),total=block["total"]))
        if block["total"]<=SIZE:
            need(len(block["rows"])==block["total"])
            data.extend(block["rows"])
        return block["total"]

    slices=traverse(read)
    need(len(data)==TOTAL)
    rows=[v[0] for v in data]
    training,journals,bad=assign(rows)
    from check_groups import check
    check(rows,training,journals)
    summary=dict(slices=slices,state="ok",stage="complete",records=len(rows),train=len(training),
                 groups=len(journals),available=sum(map(len,journals.values())),
                 eligible=sum(len(g)>=20 for g in journals.values()),conflicts=bad,
                 invalid=sum(not r["ok"] for r in rows),roster=digest(pack([training,journals])))
    if live:
        write(summary)
        print(summary)
    end=replay(read_log())
    need(all(end[k]==v for k,v in summary.items()))
    return data,training,journals


if __name__=="__main__":
    need(sys.argv[1:]==["--collect"])
    need(not any(e["stage"]=="complete" for e in read_log()))
    try:
        retrieve(True)
    except Exception as exc:
        failure=dict(state="failed",stage="stopped",kind=type(exc).__name__,
                     lines=[f.lineno for f in traceback.extract_tb(exc.__traceback__) if f.filename==__file__])
        write(failure)
        print(failure)
        raise SystemExit(1)
