"""Low-rate Europe PMC bibliography client. Cursors, replies and identifiers stay private."""
from datetime import datetime, timezone
from hashlib import sha256
import http.client
import json
import os
from pathlib import Path
import re
import time
from urllib import error, parse, request

HERE = Path(__file__).resolve().parent
SITE = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?"
SEED = "return-history-27-a"
MAXIMUM = 48 * 1024 * 1024


def need(condition, why="archive condition failed"):
    if not condition:
        raise ValueError(why)


def home():
    area = Path(os.environ["VF2_AUDIT_AUX"]) / "retrospective27"
    need(area.is_absolute() and area.resolve() == area and area.is_dir())
    return area


def sha(data):
    return sha256(data).hexdigest()


def pack(obj):
    return (json.dumps(obj, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False) +
            "\n").encode("ascii")


def order(domain, *args):
    return sha(pack([SEED, domain, *args]))


def utc():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def read(path, key=None):
    need(path.resolve() == path and path.is_file())
    raw = path.read_bytes()
    need(key is None or sha(raw) == key, "archive digest")
    return raw


def document(path, key=None):
    raw = read(path, key)
    obj = json.loads(raw)
    need(pack(obj) == raw)
    return obj


def put(path, raw, create=True):
    need(path.resolve() == path and not path.is_symlink())
    if create:
        with path.open("xb") as dst:
            need(dst.write(raw) == len(raw))
            dst.flush()
            os.fsync(dst.fileno())
    need(read(path) == raw)
    return sha(raw)


def url(expression, kind, size, cursor="*"):
    need(kind in ("idlist", "core") and type(size) is int and 1 <= size <= 1000)
    need(expression.isascii() and expression.startswith("SRC:MED AND ") and expression.isprintable())
    need(isinstance(cursor, str) and cursor.isascii() and cursor.isprintable() and cursor)
    q = dict(query=expression, format="json", resultType=kind, cursorMark=cursor, pageSize=size)
    result = SITE + parse.urlencode(sorted(q.items()))
    need(len(result) < 3600)
    return result


class Direct(request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def send(uri):
    need(uri.startswith(SITE) and uri.isascii() and len(uri) < 3600)
    req = request.Request(uri, headers={"User-Agent": "VenusFactory2-bibliography/1.0",
                          "Accept": "application/json", "Accept-Encoding": "identity"}, method="GET")
    code, raw, outcome = None, b"", "connection"
    try:
        try:
            reply = request.build_opener(Direct()).open(req, timeout=90)
        except error.HTTPError as exc:
            reply = exc
        with reply:
            code = reply.getcode()
            raw = reply.read(MAXIMUM + 1)
            if len(raw) > MAXIMUM:
                outcome = "oversize"
            elif reply.geturl() != uri or 300 <= code < 400:
                outcome = "redirect"
            elif code in (401, 403, 429):
                outcome = "denied"
            elif code in (408, 500, 502, 503, 504):
                outcome = "temporary"
            elif code != 200:
                outcome = "other"
            elif not raw:
                outcome = "short"
            elif not raw.lstrip().startswith(b"{"):
                outcome = "unexpected"
            else:
                size = reply.headers.get("Content-Length")
                outcome = "ok" if size is None or int(size) == len(raw) else "short"
    except http.client.IncompleteRead as exc:
        outcome, raw = "short", exc.partial
    except (TimeoutError, OSError, http.client.HTTPException):
        if code is not None:
            outcome = "short" if code in (200, 408, 500, 502, 503, 504) else "other"
    return outcome, code, raw


def request_one(directory, label, uri, online, log, sender=send, pause=time.sleep):
    need(directory.resolve() == directory and directory.is_dir() and uri.startswith(SITE))
    need(type(online) is bool and re.fullmatch(r"(day|set)-[0-9]{3,5}-[0-9]{2}", label))
    for attempt, delay in enumerate((5, 45, 120), 1):
        stub = directory / (label + "-" + str(attempt))
        start, body, end = [stub.with_suffix(k) for k in (".start", ".bin", ".end")]
        if start.exists():
            need(body.is_file() and end.is_file(), "unclosed attempt")
        else:
            need(online and not body.exists() and not end.exists(), "missing reply")
            pause(delay + 0.25)
            opening = dict(batch=label, attempt=attempt, requested=sha(uri.encode("ascii")), utc=utc())
            put(start, pack(opening))
            outcome, status, raw = sender(uri)
            data = put(body, raw)
            finishing = dict(start=sha(pack(opening)), result=outcome, status=status, bytes=len(raw),
                             sha256=data, utc=utc())
            put(end, pack(finishing))
        a, b = document(start), document(end)
        need(a == dict(batch=label, attempt=attempt, requested=sha(uri.encode("ascii")), utc=a["utc"]))
        need(b["start"] == sha(pack(a)) and a["utc"] <= b["utc"])
        payload = read(body, b["sha256"])
        need(len(payload) == b["bytes"])
        log.append((a, b))
        if b["result"] == "ok":
            need(b["status"] == 200 and 0 < len(payload) <= MAXIMUM)
            need(not any(next(directory.glob(f"{label}-{n}.*"), None) for n in range(attempt + 1, 4)))
            return payload
        need(b["result"] in ("short", "temporary", "connection") and
             b["status"] in (None, 200, 408, 500, 502, 503, 504),
             "terminal request classification")
        need(not re.search(rb"too many requests|access denied|forbidden|blocked|rate limit|quota",
                           payload[:5000], flags=re.I), "service restriction")
    raise ValueError("transient request budget exhausted")


def verify_log(directory, records):
    paths = set()
    earlier = None
    for a, b in records:
        start, end = (datetime.fromisoformat(v["utc"]) for v in (a, b))
        need(start.utcoffset().total_seconds() == end.utcoffset().total_seconds() == 0 and start <= end)
        if earlier:
            need((start - earlier).total_seconds() >= {1: 5, 2: 45, 3: 120}[a["attempt"]], "request separation")
        earlier = end
        paths.update(f"{a['batch']}-{a['attempt']}.{s}" for s in ("start", "end", "bin"))
    need(len(paths) == 3 * len(records) and paths == {f.name for f in directory.iterdir()})
