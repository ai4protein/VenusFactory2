"""Pilot statistics from one review per reserved journal and no ranking features."""
from collections import Counter
import http.client
import json
import socket
import sys
import urllib.error

import catalogue as c
import reading
import frame
import reserve as r
from catalogue import need, new, read, sha, pack

COUNTS = (1,3,5,7,8,10,12,16,17,24,29)
SIZES = (12,24,36)
LIMIT = 8*1024**2
TRANSIENT = (urllib.error.URLError,TimeoutError,ConnectionError,socket.gaierror,
             http.client.IncompleteRead,http.client.RemoteDisconnected)


def download(s,row,slot):
    try:
        raw=s.obtain(r.address(row),slot,missing=True,limit=LIMIT)
    except TRANSIENT as e:
        if isinstance(e,urllib.error.HTTPError) and e.code not in c.RETRY:
            raise
        return "unavailable",None
    return ("missing",None) if raw is None else ("received",raw)


def delivery(logs,key):
    for i in range(3):
        a,b=next(logs),next(logs)
        need(a["event"]=="start" and a["slot"]==b["slot"]==key)
        need(a["attempt"]==b["attempt"]==i+1)
        if b["event"]=="received":
            need(len(bytes.fromhex(b["sha256"]))==32 and 0<b["bytes"]<=LIMIT)
            return "received",b["sha256"]
        need(b["event"]=="failed")
        if b["http"] in (404,410):
            return "missing",None
        need(b["http"] in (*c.RETRY,None))
    return "unavailable",None


def payload(position):
    return r.FOLDER/f"{position:03d}.json"


def store(s,i,row):
    state,raw=download(s,row,f"format-{i}")
    obj=reading.structure(raw,row) if raw is not None else dict(state=state)
    entry=dict(position=i,stratum=row["stratum"],result=obj,response=sha(raw) if raw else None)
    new(payload(i),entry)
    s.note("stored",position=i,group=row["stratum"],digest=sha(pack(entry)),state=obj["state"])


def run(pin):
    series=r.frozen(pin)
    need(not any(p.exists() for p in (r.TRACE,r.REPORT,r.FOLDER)) and r.FOLDER.resolve()==r.FOLDER)
    r.FOLDER.mkdir()
    s=c.Session(r.TRACE)
    try:
        s.note("plan",digest=pin)
        for i,row in enumerate(series):
            store(s,i,row)
            print("position",i,"stored",flush=True)
        s.note("complete")
    except BaseException as exc:
        s.note("interrupted",error=type(exc).__name__)
        raise RuntimeError(type(exc).__name__) from None
    finally:
        s.close()


def recover(pin):
    rows=r.frozen(pin)
    logs=frame.events(read(r.TRACE),pin)
    records=[]
    for i,row in enumerate(rows):
        state,digest=delivery(logs,f"format-{i}")
        z=next(logs)
        raw=read(payload(i))
        entry=json.loads(raw)
        need(raw==pack(entry) and z["digest"]==sha(raw) and z["event"]=="stored")
        need(z["position"]==entry["position"]==i and row["stratum"]==entry["stratum"]==z["group"])
        need(entry["response"]==digest)
        result=entry["result"]
        reason=result["state"]
        need(reason==z["state"])
        if state=="received":
            need(reason=="parsed" or reason in reading.REASONS)
        else:
            need(reason==state)
        if reason=="parsed":
            need(12<=result["titles"]<=200 and 0<=result["contexts"]<=result["titles"])
            need(result["meta"]["license"]==reading.PUBLIC)
            need(result["reference_keys"]==sorted(set(result["reference_keys"])))
        else:
            need(set(result)=={"state"})
        records.append(entry)
    need(next(logs,None) is None and set(r.FOLDER.iterdir())=={payload(i) for i in range(len(rows))})
    return records


def summarize(items):
    data=[x["result"] for x in items]
    good=[v for v in data if v["state"]=="parsed"]
    return dict(requested=len(data),states=Counter(v["state"] for v in data),
                contexts={str(x):sum(v["contexts"]>=x for v in good) for x in COUNTS},
                titles={str(x):sum(v["titles"]>=x for v in good) for x in SIZES},
                joint={str(k):{str(j):sum(v["titles"]>=k and v["contexts"]>=j for v in good)
                               for j in COUNTS} for k in SIZES})


def verify(pin,build=False):
    sys.addaudithook(frame.offline)
    records=recover(pin)
    groups={p:summarize([v for v in records if v["stratum"]==p]) for p in r.GROUPS}
    doc=dict(plan=pin,ledger=sha(read(r.TRACE)),projections=sha(pack(records)),
             groups=groups,total=summarize(records))
    if build:
        new(r.REPORT,doc)
    need(read(r.REPORT)==pack(doc))
    for k,z in groups.items():
        print(k,dict(z["states"]),z["contexts"])
    print("report",sha(read(r.REPORT)))


if __name__=="__main__":
    need(len(sys.argv)==3 and sys.argv[1] in ("--collect","--verify"))
    if sys.argv[1]=="--collect":
        run(sys.argv[2])
    verify(sys.argv[2],sys.argv[1]=="--collect")
