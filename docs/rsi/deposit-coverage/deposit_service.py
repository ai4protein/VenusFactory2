"""A fixed, read-only query for public Crossref metadata. Never request a deposited link."""
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
import http.client
import json
import os
from pathlib import Path
import re
import sys
import time
from urllib import error, request
from urllib.parse import urlencode

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent / "evidence-availability"
sys.path.insert(0, str(STUDY))
import availability
from availability import document, need, pack, put, read, sha

need(Path(availability.__file__).resolve().parent == STUDY)
SERVICE = "https://api.crossref.org/works?"
FIELDS = ("DOI", "title", "author", "ISSN", "container-title", "member", "published", "type", "link")
DELAY = (10, 60, 180)
LIMIT = 24 * 1024 * 1024
RETRY = (408, 500, 502, 503, 504)
PROBE = (("2026-01-01", "2026-01-31"), ("2026-06-01", "2026-06-30"), ("2026-12-01", "2026-12-31"))
PROTOCOL = HERE / "capacity.lock"
REPORT = HERE / "capacity.json"


def home():
    path = Path(os.environ["VF2_DEPOSIT_CACHE"])
    need(path.is_absolute() and path.resolve() == path and path.is_dir())
    need(not path.is_relative_to(HERE.parents[2]))
    return path


def order(key, *args):
    return sha(pack(["deposit-coverage", key, *args]))


def address(span, count):
    left, right = span
    for day in span:
        need(date.fromisoformat(day).isoformat() == day and day.startswith("2026-"))
    need(left <= right and type(count) is int and 1 <= count <= 1000)
    constraints = f"type:journal-article,from-pub-date:{left},until-pub-date:{right}"
    args = {"filter": constraints, "query.title": "protein", "rows": count, "select": ",".join(FIELDS)}
    return SERVICE + urlencode(sorted(args.items()))


def unpack(payload, count):
    obj = json.loads(payload, object_pairs_hook=availability._unique)
    need(obj["status"] == "ok" and obj["message-type"] == "work-list")
    table = obj["message"]
    found = table["total-results"]
    rows = table["items"]
    need(type(found) is int and 0 <= found <= 1_000_000)
    need(type(rows) is list and len(rows) == min(found, count) and table["items-per-page"] == count)
    for row in rows:
        need(type(row) is dict and set(row).issubset(FIELDS) and row["type"] == "journal-article")
        need(type(row["DOI"]) is str and row["DOI"].casefold().startswith("10."))
    return found, rows


class Fixed(request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def more_time(value):
    if value is None:
        return 0
    if value.isdecimal():
        return int(value)
    try:
        until = parsedate_to_datetime(value)
        return max(0, int((until-datetime.now(timezone.utc)).total_seconds())+1)
    except (ValueError, TypeError, OverflowError):
        return 3601


def send(span, count):
    url = address(span, count)
    query = request.Request(url, method="GET", headers={
        "User-Agent": "VenusFactory2-bibliography/1.0 (+https://github.com/ai4protein/VenusFactory2)",
        "Accept": "application/json", "Accept-Encoding": "identity"})
    state, code, raw, wait = "connection", None, b"", 0
    try:
        try:
            response = request.build_opener(Fixed()).open(query, timeout=90)
        except error.HTTPError as exc:
            response = exc
        with response:
            code = response.getcode()
            wait = more_time(response.headers.get("Retry-After"))
            raw = response.read(LIMIT+1)
            size = response.headers.get("Content-Length")
            if len(raw) > LIMIT:
                state = "size"
            elif response.geturl() != url or 300 <= code < 400:
                state = "redirect"
            elif code in (401, 403, 429):
                state = "denied"
            elif code in RETRY:
                state = "temporary"
            elif code != 200:
                state = "error"
            elif not raw or size is not None and str(len(raw)) != size.strip():
                state = "short"
            elif not raw.lstrip().startswith(b"{"):
                state = "format"
            else:
                state = "ok"
    except http.client.IncompleteRead as exc:
        raw, state = exc.partial, "short"
    except (TimeoutError, OSError, http.client.HTTPException):
        state = "connection" if code is None else "short"
    return state, code, raw, wait


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def one(folder, number, span, count, live, log, *, fetch=send, pause=time.sleep):
    key = sha(address(span, count).encode("ascii"))
    need(folder.resolve() == folder and folder.is_dir() and type(live) is bool)
    need(type(number) is int and 0 <= number < 200)
    for attempt, delay in enumerate(DELAY, 1):
        paths = [folder / f"{number:03}-{attempt}.{kind}" for kind in ("start", "data", "end")]
        start, data, end = paths
        if not start.exists():
            need(live and not data.exists() and not end.exists(), "missing receipt")
            rest = max(delay, log[-1][1]["wait"] if log else 0)
            need(rest <= 3600, "long delay")
            pause(rest+0.25)
            signed = put(start, pack(dict(page=number, attempt=attempt, url=key, time=stamp())))
            state, code, raw, wait = fetch(span, count)
            digest = put(data, raw)
            put(end, pack(dict(start=signed, status=code, state=state, wait=wait,
                               bytes=len(raw), content=digest, time=stamp())))
        need(all(x.is_file() for x in paths), "unclosed attempt")
        a, b = document(start), document(end)
        need(a == dict(page=number, attempt=attempt, url=key, time=a["time"]))
        need(b["start"] == sha(pack(a)) and a["time"] <= b["time"])
        need(type(b["wait"]) is int and b["wait"] >= 0)
        payload = read(data, b["content"])
        need(len(payload) == b["bytes"])
        log.append([a, b])
        if b["state"] == "ok":
            need(b["status"] == 200 and 0 < len(payload) <= LIMIT)
            return payload
        need(b["state"] in {"connection", "short", "temporary"} and b["status"] in (None, 200, *RETRY),
             "service stopped")
        need(not re.search(rb"too many requests|access denied|forbidden|blocked|rate limit|quota",
                           payload[:5000], flags=re.I), "service restriction")
    raise ValueError("request attempts exhausted")


def finished(folder, log):
    names, last, rest = set(), None, 0
    for a, b in log:
        start, end = [datetime.fromisoformat(r["time"]) for r in (a, b)]
        need(start <= end and start.utcoffset().total_seconds() == end.utcoffset().total_seconds() == 0)
        if last is not None:
            need((start-last).total_seconds() >= max(rest, DELAY[a["attempt"]-1]), "calls too close")
        last, rest = end, b["wait"]
        names.update(f"{a['page']:03}-{a['attempt']}.{k}" for k in ("start", "data", "end"))
    need(len(names) == 3*len(log) and names == {f.name for f in folder.iterdir()})


def design():
    sources = ("PROTOCOL.md", "deposit_service.py", "test_deposit_service.py")
    return pack(dict(files={k: sha(read(HERE/k)) for k in sources},
                     shared=sha(read(STUDY/"availability.py")), client=availability.CLIENT,
                     requests=[sha(address(span, 1).encode()) for span in PROBE]))


def collect(key, live):
    need(read(PROTOCOL, key) == design())
    folder = home() / "capacity"
    if live:
        need(not REPORT.exists())
        folder.mkdir(mode=0o700, exist_ok=False)
    log, checks, works = [], [], []
    for i, span in enumerate(PROBE):
        payload = one(folder, i, span, 1, live, log)
        count, rows = unpack(payload, 1)
        need(count > 0)
        types = {k: type(rows[0].get(k)).__name__ for k in FIELDS}
        checks.append(dict(span=list(span), count=count, fields=types))
        works.append(rows[0])
        print("period", span[0][:7], "hits", count, flush=True)
    finished(folder, log)
    print("capacity", put(REPORT, pack(dict(plan=key, checks=checks, trace=log)), live), flush=True)
    return works


def run(args):
    if args == ["--plan"]:
        need(not REPORT.exists() and not (home() / "capacity").exists())
        print("plan", put(PROTOCOL, design()))
    else:
        need(len(args) == 2 and args[0] in ("--counts", "--check") and re.fullmatch("[0-9a-f]{64}", args[1]))
        collect(args[1], args[0] == "--counts")


if __name__ == "__main__":
    run(sys.argv[1:])
