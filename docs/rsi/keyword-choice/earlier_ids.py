"""Rebuild protected historical identifiers without observing a keyword outcome."""
import contextlib
from hashlib import sha256
from pathlib import Path
from collections import Counter
import sys,json

ROOT=Path(__file__).resolve().parent
PREVIOUS=ROOT.parent/"review_catalogue"
sys.path.insert(0,str(PREVIOUS))
with contextlib.chdir(PREVIOUS):
    import recheck
    import capacity
    import audit_identity
    from prepare_identity import wire,write,need,key,normalize,digest

def load():
    with contextlib.chdir(PREVIOUS):
        report=json.loads(recheck.SNAPSHOT.read_bytes())
        need(report["plan"]==audit_identity.LOCK,"earlier outcome not closed")
        data,batches,rows,keep,items=recheck.jobs()
        raw=recheck.LOG.read_bytes()
        need(report["audited"]==digest(raw),"prior ledger")
        logs=audit_identity.audit_log(list(map(json.loads,raw.splitlines())),recheck.CACHE,audit_identity.LOCK)
        seen=set()
        touched=set(batches["seen"])
        all_records=list(rows)
        for _,kind,group in items:
            item=audit_identity.read(kind,group,logs,seen,recheck.CACHE)
            if kind=="efetch":
                all_records.extend(item)
                for r in item:touched.update(r["neighbors"])
            else:
                touched.update(item["ids"])
        need(set(logs)==seen and sorted(touched,key=int)==json.loads(recheck.ROSTER.read_bytes())
             and digest(recheck.ROSTER.read_bytes())==report["exposure_digest"],"exposure")
        first=audit_identity.prior_sets()
        (sets,titles,dois,probes),_=audit_identity.adjusted(first,all_records)
        old_titles=len(titles)
        old_dois=len(dois)
        for r in all_records:
            if r["title"]:titles.add(bytes.fromhex(r["title"]))
            dois.update(r["dois"])
        n=0
        for _,q,p in capacity.projections():
            n+=1
            for s in (q,p):
                h=key(normalize(s))
                if h:titles.add(bytes.fromhex(h))
        need(n==544157,"incomplete archive")
        inventory=dict(review_projection=report["exposure_digest"],incoming=len(touched),
                       sources=[len(x) for x in sets],probes=len(probes),
                       titles_before=old_titles,dois_before=old_dois,dois=len(dois),titles=len(titles),
                       new_archive_rows=n)
        return inventory,(*sets,touched),titles,dois,probes

if __name__=="__main__":
    info,*_=load()
    print(info)
