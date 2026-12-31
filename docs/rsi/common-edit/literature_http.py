"""Read-only bibliographic requests. Articles, identifiers and full replies stay private."""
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
SITE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
LIMIT = 48 * 1024 * 1024
WAIT = 2.5


def need(condition, reason="record mismatch"):
    if not condition:
        raise ValueError(reason)


def sha(data):
    return sha256(data).hexdigest()


def pack(value):
    return (json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False) +
            "\n").encode("ascii")


def home():
    root = Path(os.environ["VF2_AUDIT_AUX"]) / "editor26"
    need(root.is_absolute() and root.resolve() == root and root.is_dir())
    return root


def read(path, key=None):
    need(path.resolve() == path and path.is_file())
    data = path.read_bytes()
    if key is not None:
        need(sha(data) == key, "digest mismatch in " + path.name)
    return data


def document(path, key=None):
    raw = read(path, key)
    value = json.loads(raw)
    need(pack(value) == raw)
    return value


def put(path, data, create=True):
    need(path.resolve() == path and not path.is_symlink())
    if create:
        with path.open("xb") as out:
            need(out.write(data) == len(data))
            out.flush()
            os.fsync(out.fileno())
    need(read(path) == data)
    return sha(data)


def utc():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def address(operation, fields):
    need(operation in ("esearch", "efetch") and fields.get("db") == "pubmed")
    need(set(fields) == ({"db", "term", "retmode", "retmax"} if operation == "esearch"
                         else {"db", "id", "retmode"}))
    if operation == "efetch":
        ids = fields["id"].split(",")
        need(all(re.fullmatch(r"[1-9][0-9]{0,9}", x) for x in ids) and len(ids) == len(set(ids)) <= 100)
        need(fields["retmode"] == "xml")
    else:
        need(fields["retmode"] == "json" and fields["retmax"] == 9999 and len(fields["term"]) < 200)
    return SITE + operation + ".fcgi?" + parse.urlencode(sorted(fields.items()))


def network(url):
    need(url.startswith(SITE) and len(url) < 1900)
    q = request.Request(url, headers={"User-Agent": "VenusFactory2-bibliographic-audit/1.0",
                                      "Accept-Encoding": "identity"}, method="GET")
    status, result, raw = None, "connection", b""
    try:
        try:
            stream = request.build_opener(NoRedirect()).open(q, timeout=60)
        except error.HTTPError as exc:
            stream = exc
        with stream:
            status = stream.getcode()
            raw = stream.read(LIMIT + 1)
            if len(raw) > LIMIT:
                result = "too_large"
            elif stream.geturl() != url:
                result = "redirect"
            elif status in (408, 500, 502, 503, 504):
                result = "temporary"
            elif status != 200:
                result = "denied" if status in (401, 403, 429) else "other"
            elif not raw:
                result = "empty"
            elif re.search(rb"api rate limit exceeded|too many requests|access denied|<ERROR>", raw[:1000], re.I):
                result = "refused"
            else:
                expected = stream.headers.get("Content-Length")
                result = "ok" if expected is None or int(expected) == len(raw) else "short"
    except http.client.IncompleteRead as exc:
        result, raw = "short", exc.partial
    except (TimeoutError, OSError, http.client.HTTPException):
        result = "connection"
    return result, status, raw


def receive(folder, key, url, online, sender=network):
    """Reuse a verified success. Never replace a partial or denied request."""
    need(folder.is_dir() and folder.resolve() == folder and re.fullmatch(r"(?:ids|xml)-[0-9]{3,4}", key))
    need(url.startswith(SITE) and len(url) < 1900 and type(online) is bool)
    signature = sha(url.encode("ascii"))
    trace = []
    for n in range(1, 4):
        stem = folder / (key + "-" + str(n))
        begin, data, finish = [stem.with_suffix(ext) for ext in (".start", ".bin", ".end")]
        if begin.exists():
            start = document(begin)
            need(start["request"] == signature and start["key"] == key and start["attempt"] == n)
            need(finish.exists() and data.exists(), "incomplete attempt")
            end = document(finish)
            need(end["start"] == sha(pack(start)))
            raw = read(data, end["body"])
            need(len(raw) == end["bytes"])
        else:
            need(online and not data.exists() and not finish.exists(), "uncached or incomplete")
            time.sleep(WAIT if n == 1 else 12 * (n - 1))
            start = dict(request=signature, key=key, attempt=n, utc=utc())
            put(begin, pack(start))
            state, status, raw = sender(url)
            actual = put(data, raw)
            end = dict(start=sha(pack(start)), status=status, result=state, utc=utc(),
                       bytes=len(raw), body=actual)
            put(finish, pack(end))
        trace.append([start, end])
        need(start["utc"] <= end["utc"])
        if end["result"] == "ok":
            need(end["status"] == 200 and raw and len(raw) <= LIMIT)
            need(not any(next(folder.glob(f"{key}-{k}.*"), None) for k in range(n + 1, 4)))
            return raw, trace
        need(end["result"] in ("temporary", "connection", "short", "empty"), "service refusal or terminal issue")
    raise ValueError("temporary failures exhausted")


def consistent(folder, trace):
    names = set()
    prior = None
    for start, end in trace:
        a, b = [datetime.fromisoformat(z["utc"]) for z in (start, end)]
        need(a.utcoffset().total_seconds() == b.utcoffset().total_seconds() == 0 and a <= b)
        if prior is not None:
            need((a - prior).total_seconds() >= 2, "rate check")
        prior = b
        key = start["key"] + "-" + str(start["attempt"])
        names.update(key + ext for ext in (".start", ".bin", ".end"))
    need(len(names) == 3 * len(trace) and names == {f.name for f in folder.iterdir()})
