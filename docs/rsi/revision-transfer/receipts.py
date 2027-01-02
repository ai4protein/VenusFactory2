"""Fetch the two fixed public metadata feeds, retaining counts and digest-only links."""
from __future__ import annotations

from datetime import datetime, timezone
from http.client import HTTPException
from pathlib import Path
import os
import ssl
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import source as s


def now():
    return datetime.now(timezone.utc).isoformat()


class Direct(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request(endpoint):
    req = Request(endpoint, headers={"Accept": "application/json",
                                    "User-Agent": "VenusFactory2-publication-metadata-feasibility/1.0"})
    with build_opener(Direct).open(req, timeout=40) as reply:
        s.require(reply.status == 200 and reply.geturl() == endpoint, "endpoint mismatch")
        return reply.read(s.PAGE_LIMIT+1)


def put(file, obj):
    raw = s.encoded(obj)
    s.require(not file.is_symlink() and file.parent.resolve() == file.parent)
    with file.open("xb") as handle:
        s.require(handle.write(raw) == len(raw))
        handle.flush()
        os.fsync(handle.fileno())
    s.require(file.read_bytes() == raw)
    return s.sha(raw)


def files(base, tag):
    for serial in range(1, 101):
        trial = base/f"{tag}-try{serial:02d}.json"
        if not trial.exists():
            return trial
    raise ValueError("too many attempts")


def obtain(base, span, cursor, total, tag, get=request, wait=time.sleep):
    endpoint = s.url(span, cursor)
    pins = {k: s.sha((s.AREA/k).read_bytes()) for k in ("SAMPLING.md", "source.py", "receipts.py")}
    for trial in range(3):
        wait(2 if trial == 0 else 10*trial)
        attempted = files(base, tag)
        r = dict(endpoint=endpoint, started=now(), code=pins)
        retry = False
        try:
            raw = get(endpoint)
            r.update(length=len(raw), digest=s.sha(raw))
            result = s.parse(raw, span, cursor, total)
        except HTTPError as exc:
            with exc:
                r.update(status="status", http=exc.code)
                retry = exc.code in (500, 502, 503, 504) and "Retry-After" not in exc.headers
        except (TimeoutError, HTTPException, URLError, OSError) as exc:
            r.update(status="network", reason=type(exc).__name__)
            retry = not isinstance(getattr(exc, "reason", exc), ssl.SSLCertVerificationError)
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            r.update(status="schema", reason=type(exc).__name__)
        else:
            r.update(status="ok", ended=now(), columns=s.sha(s.encoded(result)))
            pin = put(attempted, r)
            return dict(receipt=attempted.name, pin=pin, page=result)
        r["ended"] = now()
        put(attempted, r)
        print("Failure", tag, attempted.name, r["status"], r.get("http", ""), flush=True)
        if not retry:
            break
    raise ValueError("request stopped, see the retained receipts")


def validate(base, expected_pin, item, span, cursor, total, tag):
    name = item["receipt"]
    record = base/name
    s.require(record.parent == base and name.startswith(tag+"-try") and name.endswith(".json"))
    entry = s.read(record, item["pin"])
    page = item["page"]
    s.require(entry["status"] == "ok" and entry["endpoint"] == s.url(span, cursor))
    s.require(entry["columns"] == s.sha(s.encoded(page)))
    s.require(page["cursor"] == cursor and (total is None or page["total"] == total))
    s.require(len(page["rows"]) == page["n"] and 0 < page["n"] <= 100)
    s.require(cursor+page["n"] <= page["total"] <= 5000)
    s.require(entry["code"]["SAMPLING.md"] == expected_pin)
    s.require(entry["code"] == {k: s.sha((s.AREA/k).read_bytes())
                                for k in ("SAMPLING.md", "source.py", "receipts.py")})
    return page


def collect(directory, pin, fetch=False, read_page=obtain, spans=None):
    s.check_directory(directory)
    s.require(s.sha((s.AREA/"SAMPLING.md").read_bytes()) == pin)
    selected = list(s.periods()) if spans is None else list(spans)
    index = []
    count = 0
    for i, span in enumerate(selected):
        cursor, total = 0, None
        pages = []
        while total is None or cursor < total:
            tag = f"part-{i:02d}-{cursor:04d}"
            file = directory/f"{tag}.json"
            s.require(count < 2000, "metadata request budget exceeded")
            if fetch and not file.exists():
                record = read_page(directory, span, cursor, total, tag)
                put(file, record)
            item = s.read(file)
            result = validate(directory, pin, item, span, cursor, total, tag)
            total = result["total"]
            cursor += result["n"]
            pages.append([file.name, s.sha(s.encoded(item))])
            count += 1
        s.require(cursor == total)
        index.append(dict(span=list(span), count=total, pages=pages))
        if fetch:
            print("Quarter feed", i+1, "of", len(selected), "pages", count, flush=True)
    return dict(sampling=pin, periods=index)


def main():
    s.require(len(sys.argv) == 4 and sys.argv[1] in ("--retrieve", "--verify"))
    base, pin = Path(sys.argv[2]), sys.argv[3]
    fresh = sys.argv[1] == "--retrieve"
    manifest = base/"complete.json"
    s.require(not fresh or not manifest.exists())
    bundle = collect(base, pin, fresh)
    if fresh:
        s.require(collect(base, pin) == bundle)
        put(manifest, bundle)
    s.require(s.read(manifest) == bundle)
    print("Complete digest", s.sha(s.encoded(bundle)))


if __name__ == "__main__":
    main()
