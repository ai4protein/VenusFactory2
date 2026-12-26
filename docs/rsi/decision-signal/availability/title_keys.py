"""Title hashes only. No judgments or clinical records."""
import json,time,sys
from datetime import datetime,timezone
from hashlib import sha256
from urllib.parse import urlencode
from urllib.request import Request,build_opener
from audit import HERE,inputs
from inventory import Direct
from scripts.evidence_lab import operator_titles as old

def binary(x):
    return json.dumps(x,sort_keys=True,separators=(",",":")).encode()

def check(flag):
    if not flag:
        raise ValueError("title projection check")

def log(**event):
    with (HERE/"metadata.jsonl").open("ab") as stream:
        stream.write(binary(dict(utc=datetime.now(timezone.utc).isoformat(),**event))+b"\n")

def packets():
    ids=sorted({p for rows in inputs().values() for _,p in rows})
    check(len(ids)==30596)
    for start in range(0,len(ids),1000):
        yield start//1000,list(map(str,ids[start:start+1000]))

def request(group):
    query="SRC:MED AND ("+" OR ".join("EXT_ID:"+pid for pid in group)+")"
    data=urlencode([("query",query),("pageSize",len(group)),("resultType","lite"),("format","json")])
    check(sha256(("POST\n"+old.ENDPOINT+"\n"+data).encode()).hexdigest()==old._request_hash(group))
    req=Request(old.ENDPOINT,data.encode("ascii"),headers={"User-Agent":"VF-bibliographic-inventory/1.0"})
    with build_opener(Direct).open(req,timeout=75) as r:
        check(r.status==200 and r.url==old.ENDPOINT)
        raw=r.read(12*1024*1024)
    check(len(raw)<12*1024*1024)
    response=json.loads(raw)
    records=response["resultList"]["result"]
    check(len(records)==response["hitCount"]<=len(group))
    projected={}
    for item in records:
        pid=item["id"]
        check(item["source"]=="MED" and pid in group and pid not in projected)
        name=old._normal(item.get("title") or "")
        projected[pid]=old._title_hash(name).hex() if name else None
    return binary(projected),len(projected)

def collect():
    if (HERE/"PROTOCOL.md").exists():
        raise RuntimeError("Run a copy of the Python files in a fresh private directory")
    folder=HERE/"title-hashes-private"
    folder.mkdir(exist_ok=True)
    for i,group in packets():
        dst=folder/str(i)
        info=dict(page=i,request=old._request_hash(group),requested=len(group))
        if dst.exists():
            continue
        for attempt in range(1,4):
            log(event="request",attempt=attempt,**info)
            try:
                body,n=request(group)
            except BaseException as exc:
                code=getattr(exc,"code",None)
                log(event="failure",error=type(exc).__name__,code=code,attempt=attempt,**info)
                if attempt==3 or not (code in (429,500,502,503,504) or (code is None and isinstance(exc,OSError))):
                    raise
                time.sleep(10*attempt)
                continue
            with dst.open("xb") as f:
                f.write(body)
            log(event="success",attempt=attempt,projection=sha256(body).hexdigest(),count=n,**info)
            print(i,n,flush=True)
            time.sleep(1)
            break

if __name__=="__main__":
    check(sys.argv[1:]==["--hashes"])
    collect()
