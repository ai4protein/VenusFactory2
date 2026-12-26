"""GO bibliography availability. Retain PMID and evidence-code pairs only."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys
import time
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from history import require, excluded, roster_hash, summary, decimal


ROOT = Path(__file__).resolve().parent
PRIVATE = ROOT/"pairs-private"
PLAN = ROOT/"plan.json"
LOG = ROOT/"requests.jsonl"
REPORT = ROOT/"counts.json"
DATE = "2026-08-05"
DOI = "10.5281/zenodo.21844811"
HOST = "https://release.geneontology.org/"+DATE+"/annotations/gaf/"
SOURCES = ("MOUSE","HUMAN","YEAST","ARATH","DROME","CAEEL")
CODES = "EXP IDA IPI IMP IGI IEP HTP HDA HMP HGI HEP IBA IBD IKR IRD ISS ISO ISA ISM IGC RCA TAS NAS IC ND IEA".split()
VALID = frozenset(k.encode("ascii") for k in CODES)
PIN = "abaeb4e1d623b48ff2154d86b27eb18845c8c9e92bd5ade653a13aa33faf64f6"
LIMIT = 250_000_000
MAX_TEXT = 2_000_000_000
MAX_LINE = 1_000_000


def pack(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",",":"), allow_nan=False)+"\n").encode("ascii")


def digest(data):
    return sha256(data).hexdigest()


def at():
    return datetime.now(timezone.utc).isoformat()


def store(path, doc):
    with path.open("xb") as f:
        f.write(pack(doc))
        f.flush()
        os.fsync(f.fileno())


def ledger(event):
    require(not LOG.is_symlink(), "log link")
    with LOG.open("ab") as f:
        f.write(pack(event))
        f.flush()
        os.fsync(f.fileno())


def plan(parts):
    hist = summary(parts)
    require(hist["distinct"] == 2017223 and hist["sha256"] == PIN, "historical inventory")
    return dict(date=DATE, doi=DOI, codes=CODES, order=SOURCES, timeout=75, source_deadline=150,
                workers=1, delay=2, attempts=1, history=hist, fields=[6,7],
                urls={source:HOST+source+"-uniprot.gaf.gz" for source in SOURCES},
                methods={name:digest((ROOT/name).read_bytes()) for name in
                         ("PROTOCOL.md","history.py","bibliography.py","test_bibliography.py")})


def freeze():
    require(not any(p.exists() for p in (PLAN,PRIVATE,LOG,REPORT)), "already initialized")
    doc = plan(excluded())
    PRIVATE.mkdir()
    store(PLAN, doc)
    store(ROOT/"lock.json", dict(at=at(), plan=digest(pack(doc))))
    print("plan", digest(pack(doc)))


def projected(line, counts):
    require(line.count(b"\t") == 16, "invalid GAF width")
    cut = 0
    for _ in range(5):
        cut = line.index(b"\t", cut)+1
    middle = line.index(b"\t", cut)
    last = line.index(b"\t", middle+1)
    refs = [item[5:] for item in line[cut:middle].split(b"|") if item.startswith(b"PMID:")]
    if not refs:
        counts["no_pmid"] += 1
        return
    if any(not re.fullmatch(rb"[1-9][0-9]{0,8}", pid) for pid in refs):
        counts["malformed_pmid"] += 1
        return
    if len(set(refs)) != 1:
        counts["ambiguous_pmid"] += 1
        return
    code = line[middle+1:last]
    if code not in VALID:
        counts["unknown_code"] += 1
        return
    counts["usable"] += 1
    return refs[0].decode("ascii"), code.decode("ascii")


class Reader:
    def __init__(self, response, deadline):
        self.raw = response
        self.deadline = deadline
        self.sha = sha256()
        self.size = 0

    def read(self, n):
        require(0 <= n <= MAX_LINE, "unbounded read")
        if time.monotonic() > self.deadline:
            raise TimeoutError()
        data = self.raw.read(n)
        self.size += len(data)
        require(self.size <= LIMIT, "source exceeds bound")
        self.sha.update(data)
        return data


def stream(response, deadline):
    reader = Reader(response, deadline)
    records = defaultdict(set)
    counts = Counter(no_pmid=0, malformed_pmid=0, ambiguous_pmid=0, unknown_code=0, usable=0)
    rows = n = 0
    version = None
    dates = set()
    with gzip.GzipFile(fileobj=reader, mode="rb") as f:
        while True:
            line = f.readline(MAX_LINE+1)
            if not line:
                break
            n += len(line)
            require(n <= MAX_TEXT and len(line) <= MAX_LINE, "row limit")
            if line.startswith(b"!"):
                if line.lower().startswith(b"!gaf-version:"):
                    require(line.partition(b":")[2].strip() == b"2.2", "unexpected GAF version")
                    version = "2.2"
                if line.lower().startswith(b"!date-generated:"):
                    date = re.match(rb"!\S+:\s*([0-9]{4}-[0-9]{2}-[0-9]{2})",line)
                    if date:
                        dates.add(date[1].decode("ascii"))
                continue
            if line in (b"\n", b"\r\n"):
                continue
            require(version == "2.2", "missing header")
            rows += 1
            item = projected(line, counts)
            if item is not None:
                pid, code = item
                records[pid].add(code)
    require(rows == counts.total() and records, "empty or incomplete projection")
    result = {p:sorted(codes) for p,codes in records.items()}
    info = dict(rows=rows, header_version=version, header_dates=sorted(dates), rows_by_status=dict(counts),
                compressed_bytes=reader.size, compressed_sha256=reader.sha.hexdigest(),
                projection=digest(pack(result)), pairs=sum(map(len,result.values())), pmids=len(result))
    return result, info


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def once(url, metadata):
    deadline = time.monotonic()+150
    req = Request(url, headers={"Accept-Encoding":"identity",
                  "User-Agent":"VenusFactory2-bibliographic-citation-inventory/1.0"})
    with build_opener(NoRedirect()).open(req, timeout=75) as response:
        metadata.update(status=response.status)
        require(response.status == 200 and response.url == url, "HTTP status or URL")
        length = response.headers.get("Content-Length")
        if length is not None:
            require(0 < int(length) <= LIMIT, "compressed length")
        result, info = stream(response, deadline)
        require(length is None or int(length) == info["compressed_bytes"], "truncated stream")
        require(time.monotonic() <= deadline, "deadline")
        return result, info


def acquire(doc, send=once, wait=time.sleep):
    require(not LOG.exists() and not any(PRIVATE.iterdir()), "prior attempt, no retries")
    for i, source in enumerate(SOURCES):
        if i:
            wait(2)
        base = dict(plan=digest(pack(doc)), source=source, url=doc["urls"][source], at=at())
        ledger(dict(base,phase="request"))
        meta = {}
        try:
            pairs, info = send(base["url"], meta)
            store(PRIVATE/(source+".json"), pairs)
            event = dict(base, phase="success", finished=at(), **meta, **info)
        except BaseException as exc:
            if isinstance(exc, HTTPError):
                meta.update(status=exc.code)
                exc.close()
            reason = getattr(exc, "reason", exc)
            event = dict(base, phase="failure", finished=at(), error=type(exc).__name__,
                         reason=type(reason).__name__, **meta)
            if type(exc) is ValueError and str(exc) in {
                    "invalid GAF width", "unbounded read", "source exceeds bound", "row limit",
                    "unexpected GAF version", "missing header", "empty or incomplete projection",
                    "HTTP status or URL", "compressed length", "truncated stream", "deadline"}:
                event["check"] = str(exc)
            if isinstance(exc,(KeyboardInterrupt,SystemExit)):
                ledger(event)
                raise
        ledger(event)
        print(source, event["phase"], event.get("status"), event.get("pmids"), event.get("error"),
              event.get("check"), flush=True)


def replay(doc):
    log = LOG.read_bytes()
    entries = [json.loads(line) for line in log.splitlines()]
    lock = json.loads((ROOT/"lock.json").read_bytes())
    require(digest(pack(doc)) == lock["plan"] and len(entries) == 2*len(SOURCES)
            and b"".join(map(pack, entries)) == log, "ledger")
    previous = lock["at"]
    sources = {}
    for i,s in enumerate(SOURCES):
        start, end = entries[2*i:2*i+2]
        require(start == dict(plan=lock["plan"], source=s, url=doc["urls"][s], at=start["at"],phase="request")
                and previous <= start["at"] <= end["finished"]
                and all(end.get(k) == v for k,v in start.items() if k != "phase"), "event mismatch")
        previous = end["finished"]
        path = PRIVATE/(s+".json")
        if end["phase"] == "failure":
            require(end["error"] and not path.exists(), "partial source")
            continue
        require(end["phase"] == "success" and end["status"] == 200
                and end["header_version"] == "2.2" and not path.is_symlink(), "success event")
        values = json.loads(path.read_bytes())
        require(all(decimal(pid) and codes and codes == sorted(set(codes)) and set(codes) <= set(CODES)
                    for pid,codes in values.items()), "private projection schema")
        require(digest(pack(values)) == end["projection"] == digest(path.read_bytes())
                and len(values) == end["pmids"] and sum(map(len,values.values())) == end["pairs"]
                and end["rows"] == sum(end["rows_by_status"].values()), "private projection hash")
        sources[s] = values
    require({p.name for p in PRIVATE.iterdir()} == {s+".json" for s in sources}, "extraneous file")
    return sources, digest(log)


def describe(values, ids):
    codes = Counter(dict.fromkeys(CODES,0))
    size = Counter()
    for pid in ids:
        codes.update(values[pid])
        size[str(len(values[pid]))] += 1
    return dict(distinct_pmids=len(ids), by_code=dict(codes), pmids_by_code_count=dict(size),
                pairs=sum(codes.values()), roster_sha256=roster_hash(ids))


def aggregate(sources, parts):
    pooled = defaultdict(set)
    multiplicity = Counter()
    for docs in sources.values():
        for p,codes in docs.items():
            pooled[p].update(codes)
            multiplicity[p] += 1
    previous = set().union(*parts.values())
    shared = {p for p,n in multiplicity.items() if n > 1 and p not in previous}

    def entry(docs):
        fresh = docs.keys() - previous
        removed = {stage: len(docs.keys() & identifiers) for stage,identifiers in parts.items()}
        require(sum(removed.values())+len(fresh)==len(docs), "nonexclusive history layers")
        return dict(original=describe(docs,docs.keys()), removed=removed,
                    fresh=describe(docs,fresh), shared=len(fresh & shared),
                    exclusive=describe(docs,fresh-shared))
    outputs = {s:entry(v) for s,v in sources.items()}
    combined = entry(pooled)
    require(sum(v["exclusive"]["distinct_pmids"] for v in outputs.values())
            == combined["fresh"]["distinct_pmids"]-len(shared), "balance")
    return dict(sources=outputs, pooled=combined,
                failed=[s for s in SOURCES if s not in sources],
                overlap_after_history={s:{t:len((a.keys() & b.keys()) - previous)
                                          for t,b in sources.items()} for s,a in sources.items()})


def main(action):
    if action == "freeze":
        return freeze()
    require(action in ("collect","audit","verify"), "action")
    parts = excluded()
    doc = plan(parts)
    require(PLAN.read_bytes() == pack(doc)
            and json.loads((ROOT/"lock.json").read_bytes())["plan"] == digest(pack(doc)), "plan drift")
    if action == "collect":
        return acquire(doc)
    sources, ledger_hash = replay(doc)
    result = aggregate(sources,parts)
    result.update(history=doc["history"], date=DATE, doi=DOI, plan=digest(pack(doc)), ledger=ledger_hash)
    if action == "audit":
        store(REPORT,result)
    require(REPORT.read_bytes() == pack(result), "changed summary")
    print("verified",digest(pack(result)), "successful", len(sources), "failed", len(result["failed"]))
    for s,v in [*result["sources"].items(),("pooled",result["pooled"])]:
        print(s, *(v[k]["distinct_pmids"] for k in ("original","fresh","exclusive")))


if __name__ == "__main__":
    main(sys.argv[1])
