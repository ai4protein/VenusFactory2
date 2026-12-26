"""Check only Zenodo record metadata and the pinned public labels archive."""
from datetime import datetime, timezone
from hashlib import sha256, md5
import json
from pathlib import Path
import sys
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, build_opener

ROOT = Path(__file__).resolve().parent
API = "https://zenodo.org/api/records/3672781"
FILE = "upclass_labels.tar.gz"
CONTENT = API+"/files/"+FILE+"/content"
HASH = "0834177121b6b4f3f651a13221568aab"
LENGTH = 27589770
LEDGER = ROOT/"requests.jsonl"
META = ROOT/"metadata.json"
ZIP = ROOT/FILE


def now():
    return datetime.now(timezone.utc).isoformat()


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def dump(obj):
    return (json.dumps(obj,sort_keys=True)+"\n").encode()


def save(path,data):
    check(not path.is_symlink(),"Indirect target")
    if path.exists():
        check(path.read_bytes()==data,"Changed content")
    else:
        with path.open("xb") as target:
            target.write(data)


def append(row):
    check(not LEDGER.is_symlink(),"Indirect receipt")
    with LEDGER.open("ab") as log:
        log.write(dump(row))


class LocalOnly(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def metadata(raw):
    record = json.loads(raw)
    fields = record["metadata"]
    license_id = fields["license"]["id"].lower()
    candidates = [item for item in record["files"] if item["key"]==FILE]
    check(str(record["id"])=="3672781" and license_id=="cc-by-4.0" and fields["access_right"]=="open"
          and len(candidates)==1,"Unverified record or access terms")
    item = candidates[0]
    check(item["checksum"]=="md5:"+HASH and item["size"]==LENGTH and item["links"]["self"]==CONTENT,
          "Unpinned archive reference")
    return dict(id=3672781,license=license_id,access_right="open",doi=fields["doi"],source=API,
                name=FILE,size=LENGTH,md5=HASH,download=CONTENT,response=sha256(raw).hexdigest())


def validate(raw):
    check(len(raw)==LENGTH and md5(raw,usedforsecurity=False).hexdigest()==HASH
          and raw[:2]==b"\x1f\x8b","Invalid labels bytes")


def issued():
    return [json.loads(line) for line in LEDGER.read_bytes().splitlines()] if LEDGER.exists() else []


def get(url):
    check(url in {API,CONTENT},"Unapproved URL")
    pending = [r for r in issued() if r["url"]==url]
    check(all(r.get("status") not in {401,403,404} and r["phase"]!="success" for r in pending),
          "Closed acquisition")
    req = dict(at=now(),url=url,method="GET",attempt=1+sum(r["phase"]=="request" for r in pending))
    append(dict(req,phase="request"))
    try:
        with build_opener(LocalOnly()).open(url,timeout=150) as http:
            req.update(status=http.status)
            check(http.status==200 and http.url==url,"Unexpected transport")
            raw = http.read((LENGTH if url==CONTENT else 2_000_000)+1)
            req.update(sha256=sha256(raw).hexdigest(),size=len(raw))
        if url==API:
            result = dump(metadata(raw))
            save(META,result)
            req.update(projection_sha256=sha256(result).hexdigest())
        else:
            validate(raw)
            save(ZIP,raw)
            req.update(md5=HASH)
        req.update(phase="success")
    except BaseException as exc:
        req.update(phase="failure",error=type(exc).__name__,reason=type(getattr(exc,"reason",exc)).__name__)
        if isinstance(exc,HTTPError):
            req.update(status=exc.code)
            exc.close()
        raise
    finally:
        req.update(finished=now())
        append(req)
        print(json.dumps(req,sort_keys=True),flush=True)


def load(online=False):
    if online and not META.exists():
        get(API)
    meta = META.read_bytes()
    receipts = issued()
    prior = [r for r in receipts if r["phase"]=="success" and r["url"]==API]
    check(len(prior)==1 and prior[0]["projection_sha256"]==sha256(meta).hexdigest()
          and json.loads(meta)["download"]==CONTENT,"Invalid metadata receipt")
    if online and not ZIP.exists():
        get(CONTENT)
    check(ZIP.is_file() and not ZIP.is_symlink(),"Missing public label file")
    raw = ZIP.read_bytes()
    validate(raw)
    receipts = issued()
    check(len(receipts)%2==0,"Unfinished acquisition attempt")
    accepted = []
    for s,e in zip(receipts[::2],receipts[1::2],strict=True):
        check(s["phase"]=="request" and s["url"] in (API,CONTENT) and e["phase"] in ("success","failure")
              and all(s[k]==e[k] for k in ("at","url","attempt","method")) and s["at"]<=e["finished"],
              "Inconsistent request log")
        if e["phase"]=="success":
            accepted.append(e)
    check([a["url"] for a in accepted]==[API,CONTENT] and accepted[1]["sha256"]==sha256(raw).hexdigest(),
          "Unexpected response digest")
    return raw


if __name__=="__main__":
    check(sys.argv[1:] in ([],["--fetch"]),"Invalid arguments")
    print("Verified",len(load(bool(sys.argv[1:]))))
