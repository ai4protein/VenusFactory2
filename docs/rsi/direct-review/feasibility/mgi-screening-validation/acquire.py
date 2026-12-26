"""Only the four OHSU document-level administrative rosters. No article retrieval."""
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
import time
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, build_opener

ROOT = Path(__file__).resolve().parent
BASE = "https://dmice.ohsu.edu/trec-gen/data/2005/"
FILES = ("train.crosswalk.txt", "test.crosswalk.txt", "Gtrain.txt", "Gtest.txt")
LOG = ROOT / "requests.jsonl"
MAX = 400_000


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def append(event):
    if LOG.is_symlink():
        raise ValueError("Invalid ledger")
    with LOG.open("a", encoding="utf-8", newline="\n") as dest:
        dest.write(json.dumps(event, sort_keys=True)+"\n")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def issued():
    entries = [json.loads(line) for line in LOG.read_bytes().splitlines()] if LOG.exists() else []
    return entries


def fetch(name):
    file = ROOT/name
    previous = [e for e in issued() if e["url"] == BASE+name]
    if file.is_symlink():
        raise ValueError("Indirect cache")
    if file.exists():
        success = [e for e in previous if e["phase"] == "success"]
        if len(success) != 1 or success[0]["sha256"] != digest(file.read_bytes()):
            raise ValueError("Cached receipt mismatch")
        return
    if any(e.get("status") in {401,403,404} for e in previous):
        raise ValueError("Public metadata unavailable")
    event = dict(url=BASE+name, at=now(), method="GET",
                 attempt=1+sum(e["phase"] == "request" for e in previous))
    append(dict(event, phase="request"))
    try:
        with build_opener(NoRedirect()).open(event["url"], timeout=45) as response:
            event.update(status=response.status, mime=response.headers.get_content_type())
            data = response.read(MAX+1)
            event.update(size=len(data),sha256=digest(data))
            if (response.status != 200 or response.url != event["url"] or not 0 < len(data) <= MAX
                or event["mime"] not in {"text/plain","application/octet-stream"}
                or not data.isascii() or b"<html" in data.lower()):
                raise ValueError("Unexpected metadata response")
        with file.open("xb") as output:
            output.write(data)
        event.update(phase="success")
    except BaseException as exc:
        event.update(phase="failure", error=type(exc).__name__,
                     reason=type(getattr(exc,"reason",exc)).__name__)
        if isinstance(exc, HTTPError):
            event.update(status=exc.code)
            exc.close()
        raise
    finally:
        event.update(finished=now())
        append(event)
        print(json.dumps(event, sort_keys=True), flush=True)
    time.sleep(0.8)


def inspect():
    for name in FILES:
        path = ROOT/name
        if not path.exists():
            print(name, "not present")
            continue
        lines = path.read_bytes().splitlines()
        columns = Counter(len(line.split()) for line in lines)
        tabs = Counter(len(line.split(b"\t")) for line in lines)
        print(name, len(lines), dict(columns), dict(tabs))
        for i in range(min(8,max(columns))):
            fields = [line.split()[i] for line in lines if len(line.split()) > i]
            summary = dict(column=i, unique=len(set(fields)), numbers=sum(x.isdigit() for x in fields),
                           minwidth=min(map(len,fields)),maxwidth=max(map(len,fields)))
            if len(set(fields)) <= 5:
                summary["fixed_codes"] = {v.decode():n for v,n in Counter(fields).items() if
                    v in (b"2002",b"2003",b"JBC",b"JCB",b"PNAS",b"jbc",b"jcb",b"pnas",
                          b"triageG",b"G",b"0",b"1")}
            print(summary)


if __name__ == "__main__":
    if sys.argv[1:] == ["--fetch"]:
        for source in FILES:
            fetch(source)
    elif sys.argv[1:]:
        raise SystemExit("Pass --fetch only for acquisition. Otherwise inspect local files.")
    inspect()
