"""Public MED title projection. Only first-* and fetch-* use the network."""
from contextlib import contextmanager
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from http.client import HTTPException
import json
import os
from pathlib import Path
import sys
import time
import unicodedata
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, HTTPRedirectHandler, build_opener

import identity
from identity import ROOT, check, digest, pack


SIZES = {"post": 1000, "get": 150}
API = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
WAIT = 1.5
LIMIT = 16_000_000
ATTEMPTS = 3
ROSTER = ROOT/"roster-private.json"


def now():
    return datetime.now(timezone.utc).isoformat()


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


@contextmanager
def exclusive():
    path = ROOT/"writer.lock"
    check(not path.is_symlink(), "Indirect lock")
    with path.open("a+b") as file:
        if not file.tell():
            file.write(b"0")
            file.flush()
        file.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def save(path, value):
    check(not path.is_symlink(), "Indirect output")
    data = pack(value)
    if path.exists():
        check(path.read_bytes() == data, "Immutable output changed")
        return
    with path.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())


def log(path, event):
    check(not path.is_symlink(), "Indirect ledger")
    with path.open("ab") as f:
        f.write(pack(event))
        f.flush()
        os.fsync(f.fileno())


def batches(mode, ids):
    n = SIZES[mode]
    return [ids[i:i+n] for i in range(0, len(ids), n)]


def request(mode, group):
    check(0 < len(group) <= SIZES[mode] and len(group) == len(set(group))
          and all(map(identity.canonical, group)), "Invalid request IDs")
    query = "SRC:MED AND ("+" OR ".join("EXT_ID:"+p for p in group)+")"
    form = urlencode(dict(query=query, pageSize=len(group), resultType="lite", format="json"))
    url = API+"POST" if mode == "post" else API+"?"+form
    body = form.encode("ascii") if mode == "post" else None
    return Request(url, body, headers={"Accept": "application/json",
                   "User-Agent": "VenusFactory2-bibliographic-title-audit/1.0"})


def key(req):
    return digest(req.get_method().encode()+b"\n"+req.full_url.encode()+b"\n"+(req.data or b""))


def rules(mode, ids):
    groups = batches(mode, ids)
    return dict(mode=mode, batch_size=SIZES[mode], pages=len(groups), n=len(ids),
                roster_sha256=identity.roster_hash(ids), unicode=unicodedata.unidata_version,
                endpoint=API+("POST" if mode == "post" else ""), resultType="lite", workers=1,
                seconds_after_reply=WAIT, attempts=ATTEMPTS, seconds_timeout=60,
                historical_title_union=1607781, stored_fields=["MED id","title"],
                exclusions=list(identity.REASONS), order="numeric PMID ascending",
                sources={k:v[1] for k,v in identity.SOURCES.items()},
                methods={f:digest((ROOT/f).read_bytes()) for f in ("identity.py","cache.py","PROTOCOL.md")},
                requests=[key(request(mode, group)) for group in groups])


def freeze(mode):
    folder = ROOT/mode
    check(not folder.exists() and not folder.is_symlink(), "Plan already exists")
    prior = {}
    if mode == "get":
        events = (ROOT/"post"/"requests.jsonl").read_bytes()
        last = json.loads(events.splitlines()[-1])
        check(last["phase"] == "failure" and last["page"] == 0 and
              (last.get("status") in (400, 405, 413, 414, 431, 501) or
               last.get("reason") in ("RemoteDisconnected", "ConnectionResetError",
                                      "BadStatusLine", "TimeoutError")), "No eligible fallback")
        prior = dict(post_sha256=digest(events))
    ids = identity.roster()
    earlier, mgi = identity.historical_titles()
    check(len(earlier|mgi) == 1607781, "Title union changed")
    save(ROSTER, ids)
    folder.mkdir()
    (folder/"pages-private").mkdir()
    plan = rules(mode, ids)
    save(folder/"plan.json", plan)
    save(folder/"lock.json", dict(at=now(), plan=digest(pack(plan)), **prior))
    print("Frozen", mode, len(ids), plan["pages"], digest(pack(plan)), flush=True)


def load(mode):
    folder = ROOT/mode
    for path in (folder, folder/"pages-private", folder/"requests.jsonl", ROSTER,
                 folder/"lock.json", folder/"plan.json"):
        check(not path.is_symlink(), "Indirect input")
    ids = json.loads(ROSTER.read_bytes())
    identity.verify_roster(ids)
    plan = rules(mode, ids)
    lock = json.loads((folder/"lock.json").read_bytes())
    check((folder/"plan.json").read_bytes() == pack(plan) and lock["plan"] == digest(pack(plan)),
          "Changed acquisition plan")
    if mode == "get":
        check(lock["post_sha256"] == digest((ROOT/"post"/"requests.jsonl").read_bytes()),
              "Original failure record changed")
    elif (ROOT/"get").exists():
        raise ValueError("Alternative plan already frozen")
    return batches(mode, ids), lock


def project(raw, group):
    data = json.loads(raw)
    rows = data["resultList"]["result"]
    check(type(rows) is list and type(data["hitCount"]) is int and len(rows) == data["hitCount"]
          and 0 < len(rows) <= len(group), "Unexpected, empty or truncated response")
    out, valid = {}, set(group)
    for row in rows:
        p = row["id"]
        check(row["source"] == "MED" and p in valid and p not in out
              and row.get("pmid",p) == p, "Foreign, inconsistent or repeated identifier")
        title = row.get("title")
        check(title is None or type(title) is str, "Title type")
        out[p] = title or ""
    return out


def retry_seconds(headers):
    value = headers.get("Retry-After") if headers else None
    if value is None:
        return 0
    try:
        return max(0, int(value)) if value.isdigit() else max(0, parsedate_to_datetime(value).timestamp()-time.time())
    except (TypeError, ValueError, OverflowError):
        return 60


def read_ledger(path):
    if not path.exists():
        return []
    raw = path.read_bytes()
    check(raw.endswith(b"\n"), "Partial ledger line")
    return [json.loads(line) for line in raw.splitlines()]


def replay(folder, mode, groups, lock, online):
    ledger = folder/"requests.jsonl"
    events = read_ledger(ledger)
    log_pages, titles = set(), {}
    page, num, last = 0, 0, None
    for i in range(0, len(events), 2):
        check(page < len(groups), "Excess receipts")
        num += 1
        start = events[i]
        path = folder/"pages-private"/f"{page:04d}.json"
        check(start["page"] == page and start["attempt"] == num <= ATTEMPTS
              and start["request"] == key(request(mode, groups[page]))
              and start["phase"] == "request" and start["plan"] == lock["plan"]
              and start["at"] >= (last["finished"] if last else lock["at"])
              and (last is None or last["phase"] == "success" or last["retryable"]), "Request sequence")
        if i+1 == len(events):
            check(online, "Unconfirmed attempt")
            if path.exists():
                end = json.loads(path.read_bytes())["receipt"]
            else:
                end = dict(start, phase="failure", error="interrupted", reason="unconfirmed",
                           finished=now(), retryable=True, retry_after=10)
            log(ledger,end)
        else:
            end = events[i+1]
        check(end["finished"] >= start["at"] and all(end.get(k)==v for k,v in start.items() if k!="phase"),
              "Request mismatch")
        last = end
        if end["phase"] == "failure":
            continue
        check(end["phase"] == "success" and end["status"] == 200 and not path.is_symlink(), "Receipt type")
        doc = json.loads(path.read_bytes())
        values = doc["titles"]
        check(doc["receipt"] == end and set(doc)=={"titles","receipt"}
              and set(values) <= set(groups[page]) and all(type(v) is str for v in values.values())
              and len(values) == end["returned"] and digest(pack(values)) == end["projection"],
              "Changed projection")
        titles.update(values)
        log_pages.add(path.name)
        page, num = page+1, 0
    check({p.name for p in (folder/"pages-private").iterdir()} == log_pages, "Unlogged projection")
    return titles, page, num, last


def transmit(req):
    with build_opener(NoRedirect()).open(req, timeout=60) as response:
        check(response.status == 200 and response.url == req.full_url, "Unexpected redirect or status")
        raw = response.read(LIMIT+1)
        check(len(raw) <= LIMIT, "Response too large")
        return raw


def fetch(folder, mode, groups, lock, *, first, send=transmit, pause=time.sleep):
    ledger = folder/"requests.jsonl"
    _, page, attempt, last = replay(folder, mode, groups, lock, True)
    if not first:
        check(page >= 1 and (folder/"first.json").is_file(), "First batch must pass separately")
        trial = json.loads((folder/"first.json").read_bytes())
        check(trial == read_ledger(ledger)[2*trial["attempt"]-1] and trial["page"] == 0
              and trial["phase"] == "success", "First batch mismatch")
    while page < (1 if first else len(groups)):
        check(attempt < ATTEMPTS and (last is None or last["phase"] == "success"
                                      or last["retryable"]), "Stopped after a recorded failure")
        delay = WAIT if not attempt else max(10*attempt, last.get("retry_after", 0))
        pause(delay)
        req = request(mode, groups[page])
        attempt += 1
        start = dict(at=now(), page=page, attempt=attempt, requested=len(groups[page]),
                     request=key(req), plan=lock["plan"], phase="request")
        log(ledger,start)
        event = dict(start)
        try:
            raw = send(req)
            event.update(status=200, response_sha256=digest(raw), bytes=len(raw))
            values = project(raw, groups[page])
            event.update(phase="success", finished=now(), returned=len(values), projection=digest(pack(values)))
        except BaseException as exc:
            reason = getattr(exc,"reason",exc)
            retry = isinstance(exc,(HTTPException,URLError,TimeoutError,ConnectionError))
            if isinstance(exc, HTTPError):
                event.update(status=exc.code, retry_after=retry_seconds(exc.headers))
                retry = exc.code in {408,429,500,502,503,504}
                exc.close()
            event.update(phase="failure", error=type(exc).__name__, reason=type(reason).__name__,
                         retryable=retry and not isinstance(reason,PermissionError), finished=now())
            log(ledger,event)
            last = event
            print("Failed", page, attempt, event["error"], event.get("status"), event["reason"], flush=True)
            if not event["retryable"] or attempt == ATTEMPTS:
                raise RuntimeError("Batch stopped. See request ledger.") from None
            continue
        save(folder/"pages-private"/f"{page:04d}.json", dict(receipt=event,titles=values))
        log(ledger,event)
        last, page, attempt = event, page+1, 0
        if page == 1 or page%10 == 0 or page == len(groups):
            print("Completed",page,"of",len(groups),"last returned",len(values),flush=True)
    if first:
        receipt = next(r for r in read_ledger(ledger) if r["phase"]=="success" and r["page"]==0)
        check(receipt["returned"] == len(groups[0]), "Incomplete first batch. Inspect before continuing.")
        save(folder/"first.json", receipt)


def audit(mode, create):
    groups, lock = load(mode)
    folder = ROOT/mode
    titles, done, _, _ = replay(folder,mode,groups,lock,False)
    check(done == len(groups), "Unfinished collection")
    ids = identity.roster()
    check(ids == [p for block in groups for p in block], "Roster drift")
    summary, local = identity.classify(ids, titles, *identity.historical_titles())
    raw = (folder/"requests.jsonl").read_bytes()
    summary.update(pages=done, attempts=len(raw.splitlines())//2, ledger_sha256=digest(raw),
                   plan=lock["plan"], exclusions_sha256=digest(pack(local)))
    for path, value in ((folder/"exclusions-private.json",local), (folder/"summary.json",summary)):
        if create:
            save(path,value)
        check(not path.is_symlink() and path.read_bytes()==pack(value), "Audit mismatch")
    print(json.dumps(summary,sort_keys=True))


if __name__ == "__main__":
    action, mode = sys.argv[1].split("-")
    check(len(sys.argv)==2 and mode in SIZES, "Required mode post or get")
    if action == "verify":
        audit(mode,False)
    else:
        with exclusive():
            if action == "freeze":
                freeze(mode)
            elif action in ("first","fetch"):
                groups, lock = load(mode)
                fetch(ROOT/mode,mode,groups,lock,first=action=="first")
            elif action == "audit":
                audit(mode,True)
            else:
                raise SystemExit("Choose freeze, first, fetch, audit, or verify")
