"""Export public retrieval receipts without document identifiers or addresses."""
from collections import Counter
import hashlib,json,re,sys
from pathlib import Path

SAFE = {"status","utc","code","request","fingerprint","span","plan","length","size","returned",
        "offset","advertised","received","valid","sha256","attempt","lock","query","response",
        "saved","bytes","requested","client","kind","failure","mismatch","publication_key"}
FILES = {"catalogue":"manifest_attempts","directory":"directory_log","archive":"source_requests",
         "schema_example":"mapping_source","previous_reviews":"past_requests",
         "first_pass":"identity_attempts","second_pass":"audit_attempts"}


def check(yes):
    if not yes:
        raise ValueError("receipt content")


def wire(obj):
    return (json.dumps(obj,sort_keys=True,separators=(",",":"))+"\n").encode()


def fingerprint(blob):
    return hashlib.sha256(blob).hexdigest()


def project(row,stage):
    record = dict(row)
    if stage in ("catalogue","schema_example"):
        address = record.pop("url")
        check(address.startswith(("https://raw.githubusercontent.com/gckc123/",
                                  "https://api.datacite.org/","https://data.mendeley.com/")))
        record["request"] = fingerprint(address.encode())
        for k in ("files","doi","license"):
            record.pop(k,None)
    if stage=="previous_reviews":
        token=record.pop("doi")
        check(re.fullmatch("[0-9a-f]{64}",token))
        record["publication_key"]=token
    check(set(record)<=SAFE)
    for v in record.values():
        if isinstance(v,str):
            check(re.fullmatch(r"[a-zA-Z0-9 +_:./-]{1,80}",v) and "://" not in v)
    return record


def make(folder):
    runs={}
    for stage,name in FILES.items():
        path=folder/(name+".jsonl")
        if stage=="second_pass" and not path.exists():
            continue
        blob=path.read_bytes()
        rows=[project(r,stage) for r in map(json.loads,blob.splitlines())]
        runs[stage]=dict(log_digest=fingerprint(blob),events=rows,
                         counts=dict(Counter(r.get("failure","ok") for r in rows)))
    return runs


if __name__=="__main__":
    check(len(sys.argv)==2)
    obj=make(Path(sys.argv[1]))
    out=Path(__file__).resolve().parent/"retrieval.json"
    if out.exists():
        check(out.read_bytes()==wire(obj))
    else:
        with out.open("xb") as f:
            f.write(wire(obj))
    print({k:v["counts"] for k,v in obj.items()})
