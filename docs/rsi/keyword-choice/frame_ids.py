"""Conditional PubMed identifier inventory. Never request article or keyword fields."""
from datetime import date,datetime,timezone,timedelta
from urllib.request import urlopen,Request
from urllib.parse import urlencode
from http.client import IncompleteRead
from collections import Counter
from pathlib import Path
import sys,json,re,time
import frame_counts as f
from frame_counts import wire,digest,need

PLAN="a240bf430a41397a87854d0bb1fe0a5c3c49961f1c5ce630707db58dbbb13da6"
PRIVATE=f.HERE.parent/"word_private"
BASE=PRIVATE/"frame"
LOG=BASE/"attempts.jsonl"
LIMIT=9999

def plan():
    need(digest((f.HERE/"IDENTIFIERS.md").read_bytes())==PLAN,"identity plan")
    f.run(False)
    data=json.loads(f.OUT.read_bytes())
    need(data["large_enough"] and data["minimum"]==4000,"earlier stop")
    return data["topics"]

def write(path,obj):
    need(not path.is_symlink(),"path")
    b=wire(obj)
    if path.exists():
        need(path.read_bytes()==b,"changed output")
    else:
        with path.open("xb") as fp:fp.write(b)

def url(fields,year,start,end):
    need(start.year==end.year==year and start<=end,"bounds")
    text=f.query(fields,(year,))
    if (start,end)!=(date(year,1,1),date(year,12,31)):
        text=text.replace(str(year)+"[dp]",start.strftime("%Y/%m/%d")+":"+end.strftime("%Y/%m/%d")+"[dp]")
    return f.HOST+"?"+urlencode(dict(db="pubmed",tool="VenusFactory2Bibliometrics",
                                    term=text,retmode="json",retmax=LIMIT))

def validate(obj):
    ids=obj["ids"]
    need(type(ids) is list and type(obj["count"]) is int and len(ids)==min(LIMIT,obj["count"])
         and all(type(k) is str and re.fullmatch("[1-9][0-9]{0,9}",k) for k in ids)
         and len(ids)==len(set(ids)),"identifier response")

def decode(raw):
    x=json.loads(raw)["esearchresult"]
    need(not x.get("ERROR") and not x.get("error") and not any(
        v for p in ("errorlist","warninglist") for v in x.get(p,{}).values()),"invalid search")
    need(bool(x.get("querytranslation")),"no search translation")
    out=dict(count=int(x["count"]),ids=x["idlist"],translation=x["querytranslation"])
    validate(out)
    return out

def obtain(address,logs,live):
    h=digest(address.encode())
    dest=BASE/(h+".json")
    prior=[r for r in logs if r["request"]==h]
    if dest.exists():
        need(not dest.is_symlink() and prior and digest(dest.read_bytes())==prior[-1]["saved"],"cache")
        data=json.loads(dest.read_bytes())
        validate(data)
        return data
    need(live and all("failure" in row and "response" not in row for row in prior),"unresolved query")
    for i in range(len(prior),4):
        time.sleep((1,6,14,30)[i])
        ev=dict(plan=PLAN,request=h,attempt=i+1,utc=datetime.now(timezone.utc).isoformat())
        try:
            with urlopen(Request(address,headers={"User-Agent":"VenusFactory2Bibliometrics/1"}),timeout=65) as resp:
                need(resp.url==address and resp.status==200,"response identity")
                raw=resp.read(1200001)
                ev.update(response=digest(raw),status=resp.status,size=len(raw))
            need(len(raw)<=1200000,"response size")
            obj=decode(raw)
            write(dest,obj)
            ev.update(saved=digest(wire(obj)),count=obj["count"],returned=len(obj["ids"]))
            return obj
        except (OSError,IncompleteRead,ValueError,TypeError,KeyError) as e:
            ev.update(failure=type(e).__name__,status=getattr(e,"code",ev.get("status")))
            if "response" in ev or ev["status"] in (400,401,403,404,429):raise
        finally:
            with LOG.open("ab") as fp:fp.write(wire(ev))
            logs.append(ev)
    raise RuntimeError("retry limit")

def interval(begin,finish,fetch):
    obj=fetch(begin,finish)
    if obj["count"]<=LIMIT:return set(obj["ids"])
    need(begin<finish,"single day overfull")
    mid=begin+(finish-begin)//2
    merged=interval(begin,mid,fetch)|interval(mid+timedelta(days=1),finish,fetch)
    need(len(merged)==obj["count"] and set(obj["ids"])<=merged,"interval mismatch")
    return merged

def census(live):
    counts=plan()
    if live:BASE.mkdir(mode=0o700,exist_ok=True,parents=True)
    need(not PRIVATE.is_symlink() and BASE.is_dir() and not BASE.is_symlink() and not LOG.is_symlink(),"local path")
    history=list(map(json.loads,LOG.read_bytes().splitlines())) if LOG.exists() else []
    seen=set()
    cells={}
    for words in f.TERMS:
        union=set()
        for y in f.YEARS:
            def fetch(a,b):
                link=url(words,y,a,b)
                seen.add(digest(link.encode()))
                return obtain(link,history,live)
            items=interval(date(y,1,1),date(y,12,31),fetch)
            need(len(items)==counts[words[0]][str(y)],"annual count changed")
            cells[words[0],y]=items
            union.update(items)
            if live:print(words[0],y,len(items),flush=True)
        need(len(union)==counts[words[0]]["union"],"four-year total")
    saved=[r["request"] for r in history if "saved" in r]
    need(len(set(saved))==len(saved)==len(seen) and seen==set(saved)=={r["request"] for r in history},"audit")
    need({h+".json" for h in seen}|{"attempts.jsonl"}=={p.name for p in BASE.iterdir()},"unexpected projection")
    return cells,dict(plan=PLAN,counts=digest(f.OUT.read_bytes()),ledger=digest(LOG.read_bytes()),events=history)

def screen(cells,old,probes):
    n=Counter(i for ids in cells.values() for i in ids)
    stats={}
    keep={}
    for label,ids in cells.items():
        counts=Counter()
        allowed=set()
        for i in ids:
            if n[i]!=1:stage="multiple"
            elif any(i in s for s in old):stage="prior"
            elif digest(i.encode()) in probes:stage="probe"
            else:
                stage="candidate"
                allowed.add(i)
            counts[stage]+=1
        keep[label]=allowed
        stats["-".join(map(str,label))]=dict(counts=counts,total=len(ids),hash=digest(wire(sorted(allowed,key=int))))
    totals={s[0]:sum(len(x) for (t,_),x in keep.items() if t==s[0]) for s in f.TERMS}
    return keep,dict(flow=stats,candidates=totals,distinct=len(n),duplicates=sum(v>1 for v in n.values()),
                     permitted=min(totals.values())>=4000)

def verify_history():
    import earlier_ids
    details,prior,titles,dois,probes=earlier_ids.load()
    return details,prior,probes

def main(live):
    cells,receipt=census(live)
    start,old,probes=verify_history()
    _,stats=screen(cells,old,probes)
    out=dict(source=receipt,history=start,**stats)
    path=f.HERE/"inventory.json"
    if live:write(path,out)
    need(path.read_bytes()==wire(out),"screen changed")
    print(stats["candidates"],stats["permitted"])

if __name__=="__main__":
    need(sys.argv[1:] in (["--identify"],["--verify"]),"mode")
    main(sys.argv[1]=="--identify")
