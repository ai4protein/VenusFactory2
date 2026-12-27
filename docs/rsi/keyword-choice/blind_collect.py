"""Private acquisition. Do not consult the outcome files for screening or assignment."""
from datetime import datetime,timezone
from http.client import IncompleteRead
from urllib.parse import urlencode
from urllib.request import urlopen,Request
from pathlib import Path
import json,secrets,time,sys,xml.etree.ElementTree as ET

import check_field
import frame_ids as roster
from frame_counts import TERMS,YEARS,HERE,digest,wire,need
import project_metadata as pm

MASK="bac811b224fc4decdd8e2a870e59f1f3c58e9f6f46775caf1712643c96aead4a"
HOST="https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
FEATURES=roster.PRIVATE/"metadata"
SEALED=roster.PRIVATE/"sealed"
EVENTS=FEATURES/"receipts.jsonl"
PUBLIC=HERE/"eligibility_requests.json"
SEAL=roster.PRIVATE/"stage.json"
LIMIT=150

def base():
    for doc,pin in (("MASKING.md",MASK),("ASSIGNMENT.md",pm.PLAN),("IDENTIFIERS.md",roster.PLAN)):
        need(digest((HERE/doc).read_bytes())==pin,"plan mismatch")
    return check_field.verify()

def eligible():
    published=base()
    cells,inventory=roster.census(False)
    need(inventory==published["source"],"roster integrity")
    import earlier_ids
    history,sources,titles,dois,probes=earlier_ids.load()
    keep,summary=roster.screen(cells,sources,probes)
    need(wire(dict(source=inventory,history=history,**summary))==wire(published) and summary["permitted"],
         "eligibility changed")
    data={k+"-"+str(y):sorted(v,key=int) for (k,y),v in keep.items()}
    return data,(sources,titles,dois,probes)

def prepare():
    data,_=eligible()
    roster.write(SEAL,data)
    print("reconciled",len(data),sum(map(len,data.values())),flush=True)

def groups():
    pub=base()
    need(SEAL.is_file() and not SEAL.is_symlink(),"prepare first")
    cells=json.loads(SEAL.read_bytes())
    need(set(cells)==set(pub["flow"]),"cells")
    all_ids=set()
    for topic,_ in TERMS:
        for y in YEARS:
            k=topic+"-"+str(y)
            ids=cells[k]
            need(digest(wire(ids))==pub["flow"][k]["hash"] and ids==sorted(set(ids),key=int) and
                 all_ids.isdisjoint(ids),"unexpected membership")
            all_ids.update(ids)
            for n in range(0,len(ids),LIMIT):
                yield topic,y,ids[n:n+LIMIT]

def address(ids):
    need(1<=len(ids)<=LIMIT and len(ids)==len(set(ids)) and
         all(i.isascii() and i.isdecimal() and i[0]!="0" for i in ids),"bad id")
    return HOST+"?"+urlencode(dict(db="pubmed",tool="VenusFactory2Bibliometrics",
                                   retmode="xml",id=",".join(ids)))

def logs():
    need(not EVENTS.is_symlink(),"ledger")
    return list(map(json.loads,EVENTS.read_bytes().splitlines())) if EVENTS.exists() else []

def separate(ids,rows,decisions):
    need([r["number"] for r in rows]==ids and len(decisions)==len(ids),"unpaired")
    for record,selected in zip(rows,decisions,strict=True):
        need((selected is None)==(not record["documented"]),"inconsistent field")
        if selected is not None:
            need(len(selected)==len(record["x"]) and all(type(i) is int and i in (0,1) for i in selected),"mask")
    # No paper keys or words enter the sealed file. Its rows follow the private batch order.
    return wire(rows),wire(dict(nonce=secrets.token_hex(32),decisions=decisions))

def persist(path,b):
    need(not path.is_symlink(),"unsafe path")
    with path.open("xb") as f:
        f.write(b)

def retrieve(url):
    req=Request(url,headers={"User-Agent":"VenusFactory2Bibliometrics/1"})
    with urlopen(req,timeout=80) as r:
        need(r.status==200 and r.url==url,"unexpected response")
        return r.read(33554433)

def fetch(topic,y,ids,history,live):
    url=address(ids)
    token=digest(url.encode())
    before=[e for e in history if e["query"]==token]
    target=FEATURES/(token+".json")
    hidden=SEALED/(token+".json")
    if target.exists() or hidden.exists():
        need(before and target.is_file() and hidden.is_file() and
             not target.is_symlink() and not hidden.is_symlink(),"broken pair")
        raw=target.read_bytes()
        need(before[-1].get("projection")==digest(raw) and "seal" in before[-1],"changed receipt")
        rows=json.loads(raw)
        need([r["number"] for r in rows]==ids and wire(rows)==raw,"metadata sequence")
        return rows
    need(live and all("failure" in item and "response" not in item for item in before),"missing pair")
    for i in range(len(before),4):
        time.sleep((1,6,15,32)[i])
        receipt=dict(plan=MASK,query=token,attempt=i+1,topic=topic,year=y,size=len(ids),
                     utc=datetime.now(timezone.utc).isoformat())
        try:
            raw=retrieve(url)
            receipt.update(status=200,response=digest(raw),bytes=len(raw))
            need(len(raw)<=33554432,"response size")
            rows,selected=pm.decode(raw,topic,ids)
            open_data,protected=separate(ids,rows,selected)
            persist(hidden,protected)
            persist(target,open_data)
            receipt.update(projection=digest(open_data),seal=digest(protected))
            return rows
        except (OSError,IncompleteRead,ET.ParseError,ValueError,TypeError,AttributeError,KeyError) as e:
            receipt.update(failure=type(e).__name__,status=getattr(e,"code",receipt.get("status")))
            if "response" in receipt or receipt["status"] in (400,401,403,404,429):raise
        finally:
            history.append(receipt)
            with EVENTS.open("ab") as f:f.write(wire(receipt))
    raise RuntimeError("transfer exhausted")

def collect(live=False):
    plan=list(groups())
    for folder in (FEATURES,SEALED):
        if live:folder.mkdir(mode=0o700,exist_ok=True)
        need(folder.is_dir() and not folder.is_symlink() and not folder.parent.is_symlink(),"folder")
    need(FEATURES.resolve()!=SEALED.resolve(),"separation")
    ledger=logs()
    main={}
    if live:print("batches",len(plan),flush=True)
    for i,(t,y,ids) in enumerate(plan,1):
        rows=fetch(t,y,ids,ledger,live)
        for r in rows:
            need(r["number"] not in main,"duplicate")
            main[r["number"]]=(t,y,r)
        if live and (i==1 or i%20==0):
            print("completed batches and article count",i,len(main),flush=True)
    need(logs()==ledger,"log changed")
    expected={digest(address(batch).encode()) for _,_,batch in plan}
    ok=[r["query"] for r in ledger if "projection" in r]
    need(len(ok)==len(expected)==len(plan) and set(ok)==expected=={r["query"] for r in ledger},"unresolved")
    names={key+".json" for key in ok}
    need({p.name for p in FEATURES.iterdir()}==names|{EVENTS.name} and
         {p.name for p in SEALED.iterdir()}==names,"orphaned files")
    report=dict(mask=MASK,protocol=pm.PLAN,origin=digest((HERE/"inventory.json").read_bytes()),
                attempts=ledger,articles=len(main),batches=len(plan),checksum=digest(EVENTS.read_bytes()))
    if live:roster.write(PUBLIC,report)
    need(wire(report)==PUBLIC.read_bytes(),"release log")
    return main

if __name__=="__main__":
    need(sys.argv[1:] in (["--prepare"],["--collect"],["--verify"]),"mode")
    if sys.argv[1]=="--prepare":prepare()
    else:print("metadata records",len(collect(sys.argv[1]=="--collect")))
