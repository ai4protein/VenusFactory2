"""Overlap and size audit of document judgments only. No predictions or task fitting."""
from pathlib import Path
from hashlib import sha256
from collections import Counter
import json, re, sys, io, zipfile, urllib.request, datetime

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
sys.path.insert(0,str(BASE/"go-bibliography-validation"))
sys.path.insert(0,str(BASE/"venus-research"))
import history
from scripts.evidence_lab import operator_biblio_sources as b
from scripts.evidence_lab import operator_titles as names

URL="https://raw.githubusercontent.com/ncbi-nlp/BC6PM/master/PMtask_json.zip"
ARCHIVE="a5e23a65882c44dc422cb62ac6afd0bba0f9fa1144ea6f828233d72c5f0d31bc"


def log(**kw):
    kw["utc"]=datetime.datetime.now(datetime.timezone.utc).isoformat()
    with (HERE/"inventory.jsonl").open("a") as fh:
        fh.write(json.dumps(kw,sort_keys=True)+"\n")
    print(kw,flush=True)


def digest(payload):
    return sha256(json.dumps(payload,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def prior():
    old=set().union(*history.excluded().values())
    assert len(old)==2017223
    folder=BASE/"go-bibliography-validation"
    extra=set().union(*(json.loads((folder/"pairs-private"/(s+".json")).read_bytes()).keys() for s in b.ORDER))
    assert len(extra)==130440 and len(old|extra)==2076451
    path=BASE/"go-titles-validation"
    ids=json.loads((path/"ids-private"/"roster.json").read_bytes())
    b.references(folder,set(ids))
    records,_=b.returned(path,ids)
    previous=set().union(*b.historical(BASE))
    previous.update(names._title_hash(t) for t in records.values() if t)
    log(phase="prior",ids=len(old|extra),roster=history.roster_hash(old|extra),title_keys=len(previous))
    return old|extra,previous


def triage():
    records=[]
    log(phase="reading",url=URL)
    with urllib.request.urlopen(URL,timeout=55) as r:
        buf=r.read(3718184)
    assert sha256(buf).hexdigest()==ARCHIVE
    with zipfile.ZipFile(io.BytesIO(buf)) as z:
        for part in ("Training","Test"):
            filename=f"PMtask_Triage_{part}Set.json"
            obj=json.loads(z.read(filename))
            for doc in (obj["documents"] if isinstance(obj,dict) else obj):
                k=str(doc["id"])
                tags=doc["infons"]["relevant"]
                assert tags in ("yes","no") and re.fullmatch("[1-9][0-9]{0,8}",k)
                header=[v["text"] for v in doc["passages"] if v["infons"]["type"].lower()=="title"]
                assert len(header)==1
                records.append((part,k,names._normal(header[0]),tags))
    log(phase="read",archive=ARCHIVE,rows=len(records))
    return records


def run():
    records=triage()
    past,prior_titles=prior()
    counts=Counter(r[1] for r in records)
    titles=Counter(r[2] for r in records)
    selected=[]
    reasons={p:Counter() for p in ("Training","Test")}
    for part,k,t,label in records:
        cause=("repeated_id" if counts[k]!=1 else "prior_id" if k in past else
               "blank" if not t else "prior_title" if names._title_hash(t) in prior_titles else
               "repeated_title" if titles[t]!=1 else "eligible")
        reasons[part][cause]+=1
        if cause=="eligible":selected.append((part,k,t,label))
    log(phase="screen",eligible=len(selected),ordered_projection_sha256=digest(selected),counts=reasons)
    with (HERE/"triage-private.json").open("x",encoding="utf8") as f:
        json.dump(records,f,ensure_ascii=False)
    with (HERE/"eligible-private.json").open("x",encoding="utf8") as f:
        json.dump(selected,f,ensure_ascii=False)


if __name__=="__main__":
    try:run()
    except Exception as exc:
        log(phase="failed",error=type(exc).__name__,line=__import__("traceback").extract_tb(exc.__traceback__)[-1].lineno,status=getattr(exc,"code",None))
        raise
