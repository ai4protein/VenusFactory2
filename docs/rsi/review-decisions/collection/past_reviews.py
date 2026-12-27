"""Historical public review identity only. No candidate or result is sent."""
from prior_screen import synergy,normalize,key,need,digest,u
from pathlib import Path
from urllib.request import urlopen,Request
from urllib.parse import quote
from datetime import datetime,timezone
from http.client import IncompleteRead
import json,re,time
LOCK="598d6be647c8fd530e8a2d05c547ae9de82915bb60bb55c15a3bc5410bf4d252"
CACHE=Path("../blind_public_source/past")
LOG=Path("past_requests.jsonl")

def words(s):
    return sorted(set(map(key,s.split())))

def related(x,y):
    a,b=set(x),set(y)
    if not a or not b:
        return False
    m=len(a&b)
    return 5*m>=4*len(a|b) or (min(len(a),len(b))>=6 and 10*m>=9*min(len(a),len(b)))

def parse(content,doi):
    row=json.loads(content)["message"]
    need(row["DOI"].strip().casefold()==doi,"DOI")
    titles=set()
    for field in ("title","original-title","short-title"):
        for t in row.get(field,[]):
            s=normalize(re.sub("<[^>]*>"," ",t))
            if s:
                titles.add(s)
    need(titles,"no title")
    identifiers={doi}
    for group in (row.get("relation") or {}).values():
        for x in group:
            if x.get("id-type")=="doi":
                identifiers.add(x["id"].strip().casefold())
    return dict(publication=key(doi),titles=sorted([key(s),words(s)] for s in titles),
                cds=sorted(set(c for d in identifiers for c in u.CD.findall(d))),
                related=sorted(map(key,identifiers)))

def append(event):
    with LOG.open("a",encoding="utf8") as f:
        f.write(json.dumps(event,sort_keys=True)+"\n")

def check(path,row):
    need(not path.is_symlink() and digest(path.read_bytes())==row["saved"],"cache")
    out=json.loads(path.read_bytes())
    need(out["publication"]==row["doi"] and row["lock"]==LOCK,"source")
    return out

def get(doi,records,live):
    token=key(doi)
    path=CACHE/(token+".json")
    history=[x for x in records if x["doi"]==token]
    if path.is_file():
        return check(path,history[-1])
    need(live and not any(x.get("saved") for x in history),"missing alias")
    url="https://api.crossref.org/works/"+quote(doi,safe="/")
    for j in range(len(history),3):
        time.sleep([1.1,6,25][j])
        out=dict(lock=LOCK,doi=token,query=key(url),attempt=j+1,utc=datetime.now(timezone.utc).isoformat())
        try:
            with urlopen(Request(url,headers={"User-Agent":"VenusFactory2Bibliometrics/1","Accept":"application/json"}),timeout=38) as r:
                need(r.url.startswith("https://api.crossref.org/"),"redirect")
                body=r.read(6000001)
                out.update(status=r.status,size=len(body),response=digest(body))
            need(len(body)<=6000000,"excess")
            data=parse(body,doi)
            b=(json.dumps(data,sort_keys=True)+"\n").encode()
            with path.open("xb") as f:
                f.write(b)
            out["saved"]=digest(b)
            return data
        except (OSError,IncompleteRead,ValueError,KeyError,TypeError) as e:
            out.update(failure=type(e).__name__,code=getattr(e,"code",None))
            if out["code"] in (400,401,403,404,410,429) or "response" in out:
                if out["code"] in (401,403,429):
                    raise RuntimeError("service pause") from None
                break
        finally:
            append(out)

def collect(live=False):
    need(digest(Path("PAST_REVIEWS.md").read_bytes())==LOCK,"protocol")
    if live:
        CACHE.mkdir(mode=0o700,exist_ok=True)
    need(CACHE.is_dir() and not CACHE.is_symlink(),"directory")
    records=[json.loads(x) for x in LOG.read_text().splitlines()] if LOG.exists() else []
    found=[]
    for i,doi in enumerate(synergy(),1):
        item=get(doi,records,live)
        if item:
            found.append(item)
        if live and (i==1 or i%15==0):
            print(i,len(found),flush=True)
        need(i-len(found)<4,"service unavailable")
    return found

if __name__=="__main__":
    n=len(collect(True))
    print("confirmed",n,"unresolved",115-n)
