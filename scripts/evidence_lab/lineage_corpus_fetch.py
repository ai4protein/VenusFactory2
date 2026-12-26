"""Frozen, restartable Europe PMC metadata inventory. There is no scoring CLI."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from email.utils import parsedate_to_datetime
from http.client import HTTPException
import json
from pathlib import Path
from threading import Event, Lock
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, build_opener

from scripts.evidence_lab import lineage_corpus as c, lineage_corpus_history as h

require = h.require
load = h.titles._load
TRANSIENT = (408, 429, 500, 502, 503, 504)
WORKERS, INTERVAL, TIMEOUT, ATTEMPTS = 4, 0.75, 60, 4
MAX_BYTES = 32 * 1024 * 1024
SOURCES = ("lineage_corpus", "lineage_corpus_history", "lineage_corpus_fetch",
           "operator_titles", "operator_biblio_sources", "fetch_trial_titles",
           "trial_citations", "attribution_corpus", "relish_corpus", "memory_panel")


def codes():
    base = Path(__file__).parent
    return {k:h.digest(h.read(base/(k+".py")).replace(b"\r\n",b"\n")) for k in SOURCES}


def plan(folder, meta):
    require(meta["ids_sha256"]=="189ac99b1083950a1e22493695560ca71d52d8fd40d1d42a6432ef77bb7ab114"
            and meta["titles_sha256"]=="d59792b7806dfe7dadf1fcdbb374355628b8fa1a48ebb116e1a09a738701411d"
            and meta["pilot"] is False, "prior union")
    directory = h.directory(folder/"public")
    old = "e563d38f7404951662a9eff8e60c0967dde03662c7a73588b65536a94d23533e"
    first = h.read(Path(h.__file__)).replace(b"\r\n",b"\n").replace(h.BC_IDENTITIES.encode(),old.encode())
    source = h.read(directory/"source.jsonl")
    require(h.digest(first)==load(source.splitlines(keepends=True)[0])["method"],"projection code history")
    return dict(history=meta, earlier_local_failure=dict(reason="BC digest for retained subset",
                incorrect_sha256=old, replacement_sha256=h.BC_IDENTITIES, supplement_repeat=False),
                sources=codes(), supplement=h.digest(source), pilot=h.digest(h.read(directory/"pilot.json")),
                protocol=h.digest(h.read(h.DOCS/"PROTOCOL.md")), endpoint=c.e.BASE, years=list(c.YEARS),
                expressions={y:c.query(y) for y in c.YEARS}, salt=c.SALT, reviews=c.LIMIT,
                minimum=c.MIN_GROUPS, page_size=1000, page_limit=20, timeout=TIMEOUT,
                retries=list(TRANSIENT), attempts=ATTEMPTS, workers=WORKERS, delay=INTERVAL,
                weights=c.trial.WEIGHTS)


def seal(folder=h.ROOT):
    path = h.directory(folder/"public")/"plan.json"
    require(not path.exists() and not (folder/"pages-private").exists(),"collection already started")
    policy = plan(folder,h.history()[2])
    h.save(path,dict(at=h.now(),policy=policy))
    print("Locked policy",h.digest(h.read(path)),flush=True)


def url(year,pid,index,cursor):
    require(year in c.YEARS and type(index) is int and 1<=index<=20,"request range")
    if pid is None:
        endpoint="search"
        params=dict(query=c.query(year),cursorMark=cursor,resultType="lite")
    else:
        require(h.decimal(pid),"reference key")
        endpoint=f"MED/{pid}/references"
        params=dict(page=index)
    return c.e.BASE+endpoint+"?"+urlencode(dict(**params,format="json",pageSize=1000))


def get(address):
    req=Request(address,headers={"User-Agent":"VenusFactory2-bibliographic-inventory/1.0",
                                 "Accept":"application/json"})
    with build_opener(h.NoRedirect()).open(req,timeout=TIMEOUT) as r:
        require(r.url==address and r.status==200,"incorrect response")
        return r.read(MAX_BYTES+1)


def transient(exc,attempt):
    if isinstance(exc,HTTPError):
        if exc.code not in TRANSIENT:
            return None
    elif not isinstance(exc,(URLError,TimeoutError,ConnectionError,HTTPException)):
        return None
    if attempt>=ATTEMPTS:
        return None
    delay = 6 * 2**(attempt-1)
    after = (getattr(exc,"headers",None) or {}).get("Retry-After","").strip()
    if after:
        if after.isascii() and after.isdecimal():
            delay=max(delay,int(after))
        else:
            try:
                delay=max(delay,int(parsedate_to_datetime(after).timestamp()-time.time())+1)
            except (ValueError,OverflowError,TypeError,AttributeError):
                return None
    return delay


def when(row):
    return datetime.fromisoformat(row["at"]).timestamp()


def receipts(path,lock,selection):
    """Replay each attempt, including incomplete or failed attempts, in physical order."""
    active,successful,wait,starts={},{},{},Counter()
    last=float("-inf")
    for line in h.read(path).splitlines(keepends=True):
        row=load(line)
        key=row["request"]
        phase=row["phase"]
        kind=row["endpoint"]
        require(row["year"] in c.YEARS and kind in ("search","references") and
                row["plan"]==lock and row["selection"]==(selection if kind=="references" else None),
                "request lock")
        if phase=="request":
            require(len(active)<WORKERS and key not in active and key not in successful
                    and starts[key]+1==row["attempt"]<=ATTEMPTS
                    and when(row)>=wait.get(key,0)-0.002 and when(row)-last>INTERVAL-0.005,
                    "attempt sequence")
            starts[key]+=1
            active[key]=row
            last=when(row)
        else:
            request=active.pop(key,None)
            require(request and when(row)>=when(request) and all(row[k]==v for k,v in request.items()
                    if k not in ("at","phase")),"unpaired receipt")
            if phase=="success":
                require(row["status"]==200 and 0<=row["returned"]<=1000 and 0<row["bytes"]<=MAX_BYTES,
                        "response extent")
                successful[key]=row
            else:
                require(phase=="failure" and row["delay"] is not None and
                        row["status"] in (None,*TRANSIENT) and row["delay"]>=6*2**(starts[key]-1),
                        "terminal retrieval failure")
                wait[key]=when(row)+row["delay"]
    require(not active,"unfinished request")
    return successful,starts,wait


def _frozen(path,doc,online):
    raw=h.canonical(doc)
    if online and not path.exists():
        h.save(path,doc)
    require(h.read(path)==raw,"snapshot mismatch")
    return h.digest(raw)


class Cache:
    def __init__(self,folder,lock,online=False):
        self.public = h.directory(folder/"public")
        self.store = folder/"pages-private"
        self.lock=lock
        self.online=online
        self.path=self.public/"requests.jsonl"
        self.freeze=self.public/"selection.json"
        self.halted=Event()
        self.guard=Lock()
        self.owned=set()
        self.visited=set()
        self.next=time.monotonic()+INTERVAL
        self.selection=None
        selection=h.digest(h.read(self.freeze)) if self.freeze.exists() else None
        if self.path.exists():
            self.complete,self.starts,self.wait=receipts(self.path,lock,selection)
        else:
            self.complete,self.starts,self.wait={},Counter(),{}
        for d in [self.store,*(self.store/year for year in c.YEARS)]:
            if online:
                d.mkdir(exist_ok=True)
            h.directory(d)

    def page(self,year,pid,index,cursor):
        address=url(year,pid,index,cursor)
        key=c.e.sha(address)
        path=self.store/year/(f"{pid}-{index}.json" if pid else f"search-{index}.json")
        info=dict(plan=self.lock,selection=self.selection,year=year,
                  endpoint="references" if pid else "search",request=key)
        require((pid is None)==(self.selection is None),"unfrozen reference directory")
        with self.guard:
            require(key not in self.visited and path not in self.owned,"duplicate page request")
            self.visited.add(key)
            self.owned.add(path)
        if key in self.complete:
            receipt=self.complete[key]
            page=load(h.read(path,receipt["projection"]))
            require(all(receipt[k]==v for k,v in info.items()) and page["url"]==key and
                    page["body"]==receipt["body"] and len(page["items"])==receipt["returned"],
                    "page binding")
            return page
        require(self.online and not path.exists(),"missing receipt")
        if key in self.wait:
            time.sleep(max(0,self.wait[key]-time.time()))
        for attempt in range(self.starts[key]+1,ATTEMPTS+1):
            info["attempt"]=attempt
            with self.guard:
                time.sleep(max(0,self.next-time.monotonic()))
                require(not self.halted.is_set(),"retrieval halted")
                h.record(self.path,dict(info,phase="request",at=h.now()))
                self.next=time.monotonic()+INTERVAL
            raw=None
            try:
                raw=get(address)
                require(0<len(raw)<=MAX_BYTES,"response size")
                page=c.e.parse(json.loads(raw),pid is not None)
                page.update(url=key,body=h.digest(raw))
                h.save(path,page)
            except BaseException as exc:
                retry=transient(exc,attempt) if raw is None else None
                if retry is None:
                    self.halted.set()
                if isinstance(exc,HTTPError):
                    exc.close()
                with self.guard:
                    h.record(self.path,dict(info,phase="failure",at=h.now(),
                        status=getattr(exc,"code",None),error=type(exc).__name__,delay=retry,
                        body=None if raw is None else h.digest(raw)))
                if retry is None:
                    raise ValueError("terminal retrieval failure") from None
                self.halted.wait(retry)
            else:
                event=dict(info,phase="success",at=h.now(),status=200,bytes=len(raw),
                           body=page["body"],returned=len(page["items"]),
                           projection=h.digest(h.canonical(page)))
                with self.guard:
                    self.complete[key]=event
                    h.record(self.path,event)
                return page
        raise ValueError("exhausted retries")

    def collect(self,year,pid=None):
        try:
            rows,seen,hits,cursor=[],set(),None,"*"
            for i in range(1,21):
                if pid is None:
                    require(type(cursor) is str and cursor and cursor not in seen,"repeated search cursor")
                    seen.add(cursor)
                page=self.page(year,pid,i,cursor)
                if hits is None:
                    hits=page["hits"]
                rows.extend(page["items"])
                require(page["hits"]==hits and len(rows)<=hits and
                        (page["items"] or hits==0),"inconsistent page")
                if len(rows)==hits:
                    return rows
                cursor=page["cursor"]
            raise ValueError("incomplete page sequence")
        except BaseException:
            self.halted.set()
            raise

    def select(self,docs,history):
        cohort=c.cohort(docs,history)
        selected={y:cohort[y]["selected"] for y in c.YEARS}
        sha=_frozen(self.store/"cohort.json",cohort,self.online)
        stats={y:dict(hits=v["hits"],eligible=v["eligible"],unique=v["unique"],
                  selected=len(v["selected"]),ordered_sha256=h.digest(h.canonical(v["selected"])),
                  search_sha256=h.digest(h.canonical(docs[y]))) for y,v in cohort.items()}
        data=dict(plan=self.lock,cohort_sha256=sha,counts=stats)
        if self.online and not self.freeze.exists():
            h.save(self.freeze,dict(at=h.now(),**data))
        recorded=load(h.read(self.freeze))
        self.selection=_frozen(self.freeze,dict(at=recorded["at"],**data),False)
        if self.online:
            print("Review selection",stats,flush=True)
        require(all(len(v)==c.LIMIT for v in selected.values()),"insufficient queries")
        return selected

    def finish(self):
        events,starts,_=receipts(self.path,self.lock,self.selection)
        require(set(starts)==set(events)==self.visited and events==self.complete and
                set(self.store.rglob("*.json"))==self.owned | {self.store/"cohort.json"},
                "cache coverage")
        start=when(load(h.read(self.public/"plan.json")))
        freeze=when(load(h.read(self.freeze)))
        require(all(start<=when(v)<=freeze if v["endpoint"]=="search" else freeze<=when(v)
                    for v in events.values()),"cohort timing")
        return dict(pages=len(events),attempts=starts.total(),failures=starts.total()-len(events),
                    receipts=h.digest(h.read(self.path)),selection=self.selection,plan=self.lock)


def run(folder,online=False):
    folder=h.directory(Path(folder))
    ids,keys,meta=h.history()
    policy=plan(folder,meta)
    sealfile=folder/"public"/"plan.json"
    lock=_frozen(sealfile,dict(at=load(h.read(sealfile))["at"],policy=policy),False)
    cache=Cache(folder,lock,online)
    docs={y:cache.collect(y) for y in c.YEARS}
    selected=cache.select(docs,(ids,keys))
    refs={}
    for y in c.YEARS:
        refs[y]={}
        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            results=pool.map(lambda pid:cache.collect(y,pid),selected[y])
            for n,(pid,rows) in enumerate(zip(selected[y],results,strict=True),1):
                refs[y][pid]=rows
                if online and n%50==0:
                    print("Retrieved",y,n,flush=True)
    summary=cache.finish()
    inventories,parts=c.both(c.YEARS,docs,selected,refs,(ids,keys))
    _frozen(folder/"public"/"inventory.json",dict(summary=summary,years=inventories),online)
    return inventories,parts,(docs,selected,refs,(ids,keys))


def verify(folder):
    meta,parts,_=run(folder)
    return meta,parts


def main():
    import sys
    args=sys.argv[1:]
    if args==["--lock"]:
        seal()
    elif args==["--fetch"]:
        try:
            meta,_,_=run(h.ROOT,True)
            print("Topics",{y:m["topics"] for y,m in meta.items()},flush=True)
            require(all(m["sufficient"] for m in meta.values()),"insufficient groups")
        except BaseException as exc:
            h.record(h.ROOT/"public"/"stops.jsonl",dict(at=h.now(),error=type(exc).__name__))
            raise
    elif args==["--verify"]:
        print(verify(h.ROOT)[0])
    else:
        raise SystemExit("Use --lock, --fetch, or --verify")


if __name__=="__main__":
    main()
