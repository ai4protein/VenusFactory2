"""Availability check only. Store no judgment files or content."""
from datetime import datetime,timezone
import hashlib,json,re
from pathlib import Path
from urllib.request import build_opener,HTTPRedirectHandler,Request
from urllib.error import HTTPError
ROOT=Path(__file__).resolve().parent
GIT="https://api.github.com/repos/ir-datasets/ir-datasets-mirror"
RAW="https://raw.githubusercontent.com/ir-datasets/ir-datasets-mirror"
SOURCES={2017:("0a302cb9cd580709d9e3db9881a25d47","qrels-final-abstracts.txt"),
         2018:("a09754dec58ee90458ff8e0e7f2cb934","qrels-treceval-abstracts-2018-v2.txt")}

def log(**rec):
    with (ROOT/"events.jsonl").open("a",encoding="utf8") as f:
        print(json.dumps(dict(utc=datetime.now(timezone.utc).isoformat(),**rec),sort_keys=True),file=f)

class Direct(HTTPRedirectHandler):
    def redirect_request(self,*a,**k):
        return None

def read(url,limit):
    log(request=url)
    try:
        with build_opener(Direct).open(Request(url,headers={"User-Agent":"VF-article-roster/1.0"}),timeout=40) as r:
            raw=r.read(limit+1)
            if r.status!=200 or len(raw)>limit:
                raise ValueError("response invalid")
    except Exception as exc:
        log(error=type(exc).__name__,status=getattr(exc,"code",None))
        raise
    log(size=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    return raw

def main():
    if (ROOT/"PROTOCOL.md").exists():
        raise RuntimeError("Run a copy of the Python files in a fresh private directory")
    ref="a75ad34834bfd8dae2a2d320e380689face76042"
    data=read(f"{RAW}/{ref}/README.md",400000).decode("utf8")
    finished=set()
    for year,(pin,path) in SOURCES.items():
        row,=[l for l in data.splitlines() if pin in l and "/precmed/"+path in l]
        if f"https://mirror.ir-datasets.com/{pin}" not in row:
            raise ValueError("manifest source")
        try:
            raw=read(f"{RAW}/{ref}/{pin}",520000)
            if hashlib.md5(raw,usedforsecurity=False).hexdigest()!=pin:
                raise ValueError("archive digest")
            pairs=[]
            topics=set()
            total=0
            for line in raw.splitlines():
                if not line.strip():
                    continue
                total+=1
                prefix=re.match(rb"^\s*([0-9]+)\s+\S+\s+(\S+)\s",line)
                if not prefix:
                    raise ValueError("record shape")
                topics.add(int(prefix[1]))
                if re.fullmatch(rb"[1-9][0-9]{0,8}",prefix[2]):
                    pairs.append((int(prefix[1]),int(prefix[2])))
            if len(topics)!={2017:30,2018:50}[year] or {t for t,p in pairs}!=topics:
                raise ValueError("topic coverage")
            if not pairs or len(pairs)!=len(set(pairs)):
                raise ValueError("pair multiplicity")
            content=json.dumps(sorted(pairs),separators=(",",":")).encode()
            target=ROOT/f"ids-private-{year}.json"
            if target.exists() and target.read_bytes()!=content:
                raise ValueError("changed projection")
            if not target.exists():
                with target.open("xb") as f:
                    f.write(content)
            rec=dict(year=year,rows=total,pairs=len(pairs),topics=len(set(t for t,p in pairs)),
                     projection=hashlib.sha256(content).hexdigest())
            log(**rec)
            print(rec)
            finished.add(year)
        except Exception as exc:
            log(year=year,stop=type(exc).__name__)
            print(year,type(exc).__name__,getattr(exc,"code",None),str(exc) if isinstance(exc,ValueError) else "")
    if finished!=set(SOURCES):
        raise RuntimeError("Incomplete source collection")
if __name__=="__main__":
    main()
