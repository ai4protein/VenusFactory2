"""Read only bibliographic associations to the prespecified development sample."""
from collections import Counter
from datetime import datetime, timezone
import csv
import gzip
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
PRIVATE = ROOT / "catalogue-validation"
SIFTS = "https://ftp.ebi.ac.uk/pub/databases/msd/sifts/flatfiles/"
KINDS = ("csv", "tsv")


def check(condition, why):
    if not condition:
        raise ValueError(why)


def encode(obj):
    return (json.dumps(obj, sort_keys=True, allow_nan=False, separators=(",",":"))+"\n").encode()


def fingerprint(blob):
    return sha256(blob).hexdigest()


def save(path, data):
    payload = encode(data)
    if path.exists():
        check(not path.is_symlink() and path.read_bytes().replace(b"\r\n",b"\n")==payload,
              "existing data differ")
    else:
        with path.open("xb") as f:
            f.write(payload)


def inputs():
    evidence = json.loads((HERE.parent/"live-revision"/"lag_population.json").read_bytes())
    payload = (ROOT/"lag-validation"/"eligible.json").read_bytes()
    check(fingerprint(payload) == evidence["eligible"], "wrong cohort")
    records = json.loads(payload)
    check(len(records)==len({r["number"] for r in records})==2071, "unique articles")
    check(all(r["number"].isdecimal() and r["venue"] and r["date"].startswith("2022-")
              for r in records), "development articles only")
    return [{"paper":r["number"],"date":r["date"],"journal":r["venue"]} for r in records]


def read_links(lines, kind, membership):
    check(kind in KINDS and membership, "arguments")
    header = release = None
    hits, audit = set(), Counter()
    for row in csv.reader(lines, delimiter="," if kind=="csv" else "\t", strict=True):
        if not row:
            continue
        if row[0].startswith("#") and header is None:
            check(release is None and len(row[0])<200, "release line")
            release = fingerprint(" ".join(row).strip().encode())
            continue
        if header is None:
            header = [re.sub("[^A-Z0-9]", "", v.upper()) for v in row]
            check(len(header)==3 and len(set(header))==3, "column count")
            check("PDB" in header and "ORDINAL" in header and
                  ("PUBMEDID" in header or "PUBMED" in header), "column names")
            pdb, pm = header.index("PDB"), next(i for i,k in enumerate(header) if k.startswith("PUBMED"))
            continue
        check(len(row)==3, "column width")
        audit["rows"] += 1
        article = row[pm].strip()
        if article in membership:
            entry = row[pdb].lower().strip()
            check(re.fullmatch(r"[a-z0-9_]{4,16}",entry), "invalid entry key")
            audit["matched_rows"] += 1
            hits.add((article,fingerprint(entry.encode())))
    check(header and release and audit["rows"]>0, "empty or undated table")
    data = sorted(map(list,hits))
    return data, dict(release=release, counts=dict(audit), pairs=len(data),
                      projection=fingerprint(encode(data)))


def log(**event):
    with (PRIVATE/"attempts.jsonl").open("ab") as file:
        file.write(encode(dict(event, utc=datetime.now(timezone.utc).isoformat())))


def fetch(kind, membership):
    target = PRIVATE/(kind+".json")
    if target.exists():
        return
    url = SIFTS+kind+"/pdb_pubmed."+kind+".gz"
    log(kind=kind, event="request", source=url)
    step = "connection"
    info = {}
    try:
        request = Request(url, headers={"User-Agent":"VF2LiteratureStudy/1","Accept-Encoding":"identity"})
        with urlopen(request, timeout=90) as response:
            check(response.status==200 and response.geturl()==url, "source")
            step = "body"
            blob = response.read(32*1024*1024+1)
            check(0<len(blob)<=32*1024*1024 and blob.startswith(b"\x1f\x8b"), "gzip envelope")
            info.update(size=len(blob), sha256=fingerprint(blob))
        step = "parse"
        with gzip.open(io.BytesIO(blob), mode="rt", encoding="utf-8-sig", newline="") as f:
            projection, meta = read_links(f, kind, membership)
        info.update(meta)
        save(target, projection)
        log(kind=kind, event="complete", **info)
        print(kind, info)
    except Exception as exc:
        status = exc.code if isinstance(exc,HTTPError) else None
        underlying = type(exc.reason).__name__ if isinstance(exc,URLError) else None
        failure = dict(error=type(exc).__name__, reason=underlying, status=status, stage=step)
        if isinstance(exc,ValueError) and exc.__class__ is ValueError:
            failure["message"] = str(exc)[:80]
        log(kind=kind, event="failure", **info, **failure)
        print(kind,failure)


def run():
    rows = inputs()
    membership = {r["paper"] for r in rows}
    PRIVATE.mkdir(exist_ok=True)
    check(not PRIVATE.is_symlink(), "directory")
    for kind in KINDS:
        fetch(kind, membership)
    check(all((PRIVATE/(k+".json")).is_file() for k in KINDS), "incomplete extraction")


if __name__=="__main__":
    check(sys.argv[1:]==["--fetch-development"], "explicit development mode")
    run()
