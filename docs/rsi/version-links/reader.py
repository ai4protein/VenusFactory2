"""Fixed, read-only public metadata requests with a private append-only cache."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import time
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

BASE = Path(__file__).resolve().parent
PRIVATE = BASE.parents[3]/"version-link-validation"
API = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"


def require(ok, label):
    if not ok:
        raise ValueError(label)


def wire(data):
    return (json.dumps(data,allow_nan=False,sort_keys=True,separators=(",",":"))+"\n").encode()


def digest(value):
    if isinstance(value,str):
        value = value.encode()
    return sha256(value).hexdigest()


def save(path, data):
    blob = wire(data)
    if path.exists():
        require(not path.is_symlink() and path.read_bytes().replace(b"\r\n",b"\n")==blob, "changed output")
    else:
        with path.open("xb") as dest:
            dest.write(blob)


def append(log, record):
    with log.open("ab") as dest:
        dest.write(wire(dict(record,time=datetime.now(timezone.utc).isoformat())))


def events(folder):
    f = folder/"attempts.jsonl"
    return [json.loads(line) for line in f.read_bytes().splitlines()] if f.exists() else []


def address(query, kind, size, cursor="*"):
    return API+"?"+urlencode(dict(query=query,resultType=kind,format="json",
                                 pageSize=size,cursorMark=cursor))


def request(folder, name, url, project, live):
    require(re.fullmatch("[a-z0-9-]{1,60}",name) and url.startswith(API+"?"),"unsafe request")
    if live:
        folder.mkdir(parents=True,exist_ok=True)
    log, path = folder/"attempts.jsonl", folder/(name+".json")
    require(not any(p.is_symlink() for p in (folder,log,path)), "indirect cache")
    history = [r for r in events(folder) if r["name"]==name]
    key = digest(url)
    require(all(r["request"]==key for r in history),"request changed")
    if path.exists():
        raw = path.read_bytes()
        require(history and history[-1]["stage"]=="ok" and history[-1]["projection"]==digest(raw),
                "missing receipt")
        return json.loads(raw)
    require(live and not any(e["stage"]=="ok" for e in history),"missing data")
    if history and history[-1]["stage"]=="start":
        append(log,dict(history[-1],stage="interrupted"))
    start = 1+sum(e["stage"]=="start" for e in history)
    require(start<=4,"retry limit")
    for attempt in range(start,5):
        time.sleep((0.85,4,12,30)[attempt-1])
        row = dict(name=name,request=key,attempt=attempt)
        append(log,dict(row,stage="start"))
        try:
            req = Request(url,headers={"Accept":"application/json","User-Agent":"VenusFactory2Bibliometrics/1.0"})
            with urlopen(req,timeout=75) as stream:
                require(stream.status==200 and stream.geturl()==url,"unexpected response")
                raw = stream.read(40_000_001)
                require(len(raw)<=40_000_000,"response size")
                row.update(status=stream.status,received=digest(raw),size=len(raw))
                size = stream.headers.get("Content-Length")
                if size is not None and int(size)!=len(raw):
                    raise IOError("partial")
            obj = project(json.loads(raw))
        except Exception as exc:
            status = getattr(exc,"code",row.get("status"))
            append(log,dict(row,stage="failed",error=type(exc).__name__,status=status))
            if (attempt==4 or type(exc) is ValueError or
                    isinstance(exc,HTTPError) and exc.code not in {408,429,500,502,503,504}):
                raise
            if status==429:
                time.sleep(max(20, int(exc.headers.get("Retry-After","20"))))
        else:
            save(path,obj)
            append(log,dict(row,stage="ok",projection=digest(wire(obj))))
            return obj


def query(src, field, year):
    require(src in ("MED","PPR") and field in ("TITLE","TITLE_ABS") and
            year in [*range(2018,2026),"[2019 TO 2025]"],"unplanned query")
    flag = "HAS_PREPRINT" if src=="MED" else "HAS_PUBLISHED_VERSION"
    return f"SRC:{src} AND {flag}:Y AND PUB_YEAR:{year} AND ({field}:protein OR {field}:proteins)"
