"""MGI feasibility only. No ranking or model use. Read the local cache by default."""
import json
from pathlib import Path
import sys
import time
from urllib.error import HTTPError,URLError
from urllib.parse import urlencode
from urllib.request import build_opener
from http.client import HTTPException

from acquire import NoRedirect, ROOT, digest, now
from audit import CHECK, PRIOR, require, roster, validate_receipts
from historical_ids import audit_ids
from scripts.evidence_lab import fetch_relish as epmc

INVENTORY = "c027246a124a940cbb574a7a08c79fbcfd05adc8b9abd543d7d811e159ec37d1"
API = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?"
BANK = ROOT/"title_pages"
IDS = ROOT/"roster-private.json"
PLAN = ROOT/"title_plan.json"
LOCK = ROOT/"title_lock.json"
LOG = ROOT/"title_requests.jsonl"
SIZE = 150
WAIT = 1.0
MAX = 6_000_000


def pack(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",",":"))+"\n").encode()


def store(path, data):
    require(not path.is_symlink(), "Indirect output")
    if path.exists():
        require(path.read_bytes()==data, "Immutable data mismatch")
    else:
        with path.open("xb") as f:
            f.write(data)


def note(path, value):
    require(not path.is_symlink(), "Indirect ledger")
    with path.open("ab") as f:
        f.write(pack(value))


def locate():
    require(digest(CHECK.read_bytes())==INVENTORY and epmc.API==API, "Original feasibility snapshot changed")
    validate_receipts()
    old = json.loads(CHECK.read_bytes())["cohorts"]
    earlier, meta = audit_ids()
    require(meta["ids_sha256"]==PRIOR, "Historical IDs changed")
    records = {}
    for split in ("train","test"):
        ids = sorted(roster(split)[0]-earlier,key=int)
        require(digest(("\n".join(ids)+"\n").encode())==old[split]["retained_sha256"],
                "Frozen roster changed")
        records[split] = ids
    return records


def batches(records):
    ordered = sorted(records["train"] + records["test"], key=int)
    require(len(ordered)==len(set(ordered))==8126, "Unexpected source count")
    return [ordered[i:i+SIZE] for i in range(0,len(ordered),SIZE)]


def url(group):
    query = "SRC:MED AND ("+" OR ".join("EXT_ID:"+x for x in group)+")"
    return API+urlencode(dict(query=query, pageSize=len(group), resultType="lite", format="json"))


def rules(records):
    return dict(assignment="Only the 8126 already eligible PMIDs. No resampling or substitution.",
                input_sha256=INVENTORY,prior_ids_sha256=PRIOR,roster_sha256=digest(pack(records)),
                api=API, sort="Ascending numeric PMID across years", batch_size=SIZE,
                workers=1, delay_after_response_s=WAIT, retrieval="MED lite, no abstract or full text",
                stored_fields=["MED id","title"], pages=len(batches(records)),
                page_inventory_sha256=digest(pack([digest(url(g).encode()) for g in batches(records)])),
                retries="At most three calls per batch on transient errors. Stop on access restriction.",
                preservation="Keep first successful projection unchanged for each page, log every attempt.",
                normalization="attribution_corpus._normal: NFKC, casefold, Unicode alphanumerics, single spaces.",
                history_base=["Europe PMC reviews 2025/24 full retrieval, all 2008 index records",
                              "TREC Genomics 06/07 cached titles, GREEKC and all 2009 index records",
                              "All 2023 MED search and citations, all 2022 MED search and citations"],
                extra_history=["RELISH projected titles", "Ad hoc 2005 projected titles",
                               "BioASQ gold and candidate title fields only", "SYNERGY+ works title fields only",
                               "Earlier study records with a separate bibliographic title field"],
                history_boundary="No inference from non-title fields. No new requests for historical titles.",
                reasons=["not_returned","empty_title","prior_title","within_year","across_years"],
                duplicates="Mark every member of every non-empty duplicate set before any exclusion.",
                output="All reasons, first matching PMID locally only, counts by first reason, year and journal.",
                use="No rankings or tests. G class is used only to report aggregate counts.",
                source_sha256=digest(Path(__file__).read_bytes()),
                parser_sha256=digest(Path(epmc.__file__).read_bytes()))


def freeze():
    require(not LOG.exists() and not BANK.exists() and not LOCK.exists(),"Acquisition already started")
    records = locate()
    store(IDS,pack(records))
    store(PLAN,pack(rules(records)))
    store(LOCK,pack(dict(at=now(),sha256=digest(PLAN.read_bytes()))))
    print("Frozen",len(batches(records)),digest(PLAN.read_bytes()),flush=True)


def plan():
    lock = json.loads(LOCK.read_bytes())
    data = PLAN.read_bytes()
    require(digest(data)==lock["sha256"],"Changed plan")
    records = json.loads(IDS.read_bytes())
    require(pack(rules(records))==data, "Frozen rules or cohort changed")
    return records, lock


def receipts():
    if not LOG.exists():
        return []
    raw = [json.loads(line) for line in LOG.read_bytes().splitlines()]
    require(len(raw)%2==0,"Interrupted request")
    out = []
    for started,ended in zip(raw[::2],raw[1::2],strict=True):
        require(started["phase"]=="request" and ended["phase"] in {"success","failure"} and
                started["at"]<=ended["finished"] and all(ended[k]==v for k,v in started.items() if k!="phase"),
                "Request log mismatch")
        out.append(ended)
    return out


def one(page, group, lock, online):
    path = BANK / f"{page:04d}.json"
    addr = url(group)
    req = digest(addr.encode())
    prior = [r for r in receipts() if r["page"]==page]
    for attempt,r in enumerate(prior,1):
        require(r["attempt"]==attempt and r["at"]>=lock["at"] and r["request"]==req
                and r["requested"]==len(group) and r["plan"]==lock["sha256"],"Invalid request identity")
    if path.exists():
        rows = [r for r in prior if r["phase"]=="success"]
        raw = path.read_bytes()
        require(not path.is_symlink() and len(rows)==1 and rows[0]==prior[-1]
                and rows[0]["status"]==200 and rows[0]["projection"]==digest(raw),"Invalid title receipt")
        values = json.loads(raw)
        require(set(values)<=set(group) and all(type(t) is str for t in values.values())
                and len(values)==rows[0]["returned"] and raw==pack(values),"Invalid title projection")
        return values
    require(online and all(r["phase"]=="failure" and r.get("retryable",False) for r in prior),
            "Unavailable or incomplete page")
    for n in range(len(prior)+1,4):
        time.sleep(WAIT if n==1 else 4*(n-1))
        event = dict(at=now(),page=page,attempt=n,requested=len(group),request=req,plan=lock["sha256"])
        note(LOG,dict(event,phase="request"))
        try:
            with build_opener(NoRedirect()).open(addr,timeout=55) as response:
                event.update(status=response.status)
                payload = response.read(MAX+1)
                event.update(response_sha256=digest(payload),bytes=len(payload))
                require(response.status==200 and response.url==addr and len(payload)<=MAX,
                        "Unexpected search response")
            values = epmc.parse(json.loads(payload),group)
            raw = pack(values)
            store(path,raw)
            event.update(phase="success",projection=digest(raw),returned=len(values))
            return values
        except BaseException as exc:
            reason = getattr(exc,"reason",exc)
            retryable = isinstance(exc,(HTTPException,URLError,TimeoutError,ConnectionError))
            if isinstance(exc,HTTPError):
                event.update(status=exc.code)
                retryable = exc.code in {408,429,500,502,503,504}
                exc.close()
            event.update(phase="failure", error=type(exc).__name__,reason=type(reason).__name__,
                         retryable=retryable)
            if not retryable or n==3 or isinstance(reason,PermissionError) or path.exists():
                raise
        finally:
            note(LOG,dict(event,finished=now()))
    raise ValueError("Attempts exhausted")


def collect(online=False):
    records, lock = plan()
    require(not BANK.is_symlink(), "Indirect cache")
    if online:
        BANK.mkdir(exist_ok=True)
    groups = batches(records)
    titles = {}
    for page, group in enumerate(groups):
        titles.update(one(page,group,lock,online))
        if online and (page%10==9 or page==len(groups)-1):
            print("Metadata pages",page+1,len(groups),flush=True)
    expected = set(range(len(groups)))
    require({p.name for p in BANK.iterdir()}=={f"{k:04d}.json" for k in expected}
            and {r["page"] for r in receipts()}==expected,"Unexpected request or page")
    return titles


if __name__=="__main__":
    if sys.argv[1:]==["--freeze"]:
        freeze()
    elif sys.argv[1:] in ([],["--fetch"]):
        print("Returned",len(collect(bool(sys.argv[1:]))))
    else:
        raise SystemExit("Unknown arguments")
