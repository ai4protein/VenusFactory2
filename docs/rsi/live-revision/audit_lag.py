"""Read-only audit of a closed 2022 indexing catalogue. No outcome calculation.

Verify requests, coverage, chronology and integrity of the stored projections.
Unretained HTTP bodies and the catalogue's own assertions cannot be verified
from their receipt hashes. Only the first publication date defines membership.
"""
from calendar import monthrange
from collections import Counter
from datetime import date, datetime, timedelta
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import quote_plus


HERE = Path(__file__).resolve().parent
CACHE = HERE.parents[3]/"lag-validation"/"y2022"
FRAME = "afa53ef7166475c400b5616c49adf93c533adb66b8914e50d91ceb1948802edb"
DAY_STOP = "8b14448da8345770a11ce8a8c06c4c6a2e8d185334ffeb7be725346e4857685d"
URL = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
BASE_FIELDS = {"name", "time", "request", "attempt", "stage"}
FIELDS = {"number", "title", "doi", "venue", "date", "year", "elife", "literal",
          "links", "others", "ambiguous", "electronic", "indexed"}


def _require(ok, where):
    if not ok:
        raise ValueError("Lag audit failed at "+where)


def _hash(raw):
    return sha256(raw).hexdigest()


def _encode(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()


def _decode(raw):
    try:
        value = json.loads(raw)
        _require(_encode(value) == raw, "canonical encoding")
        return value
    except (ValueError, RecursionError, TypeError):
        raise ValueError("Invalid lag projection or receipt") from None


def _hashed(x):
    return type(x) is str and re.fullmatch("[0-9a-f]{64}", x) is not None


def _phrase(start, end):
    return f"SRC:MED AND (TITLE:protein OR TITLE:proteins) AND FIRST_PDATE:[{start} TO {end}]"


def _request(query, kind, limit):
    address = (URL+"?query="+quote_plus(query)+"&resultType="+kind+"&format=json&pageSize="
               +str(limit)+"&cursorMark=%2A")
    return _hash(address.encode("ascii"))


class _Sequence:
    """Consume receipts only in the order dictated by the reconstructed requests."""

    def __init__(self, events, read=None):
        self.events = events
        self.pos = 0
        self.previous = None
        self.read = read
        self.names = set()

    def event(self, name, fingerprint, attempt):
        _require(self.pos < len(self.events), "incomplete attempt")
        row = self.events[self.pos]
        self.pos += 1
        _require(type(row) is dict and BASE_FIELDS <= row.keys()
                 and row["name"] == name and row["request"] == fingerprint
                 and type(row["attempt"]) is int and row["attempt"] == attempt, "request order")
        try:
            stamp = datetime.fromisoformat(row["time"])
        except (TypeError, ValueError):
            raise ValueError("Invalid receipt timestamp") from None
        _require(stamp.utcoffset() == timedelta(0) and
                 (self.previous is None or self.previous <= stamp), "receipt chronology")
        self.previous = stamp
        return row

    def page(self, name, query, kind, limit):
        _require(name not in self.names, "repeated request")
        self.names.add(name)
        key = _request(query, kind, limit)
        for attempt in range(1, 5):
            start = self.event(name, key, attempt)
            _require(start.keys() == BASE_FIELDS and start["stage"] == "start", "attempt start")
            row = self.event(name, key, attempt)
            if row["stage"] == "interrupted":
                _require(row.keys() == BASE_FIELDS, "interruption")
                continue
            body = {"received", "size"}
            if body.intersection(row):
                _require(body <= row.keys() and _hashed(row["received"]) and type(row["size"]) is int
                         and 0 <= row["size"] <= 40_000_000, "response metadata")
            if row["stage"] == "failed":
                allowed = BASE_FIELDS | {"error", "status"}
                _require(row.keys() in (allowed, allowed | body) and type(row["error"]) is str
                         and re.fullmatch("[A-Za-z_][A-Za-z_0-9]*", row["error"]), "failure metadata")
                status = row["status"]
                _require((status is None or type(status) is int and 100 <= status <= 599)
                         and (status == 200) == ("received" in row), "failure status")
                _require(row["error"] != "ValueError" and (row["error"] != "HTTPError" or
                         status in (408, 429, 500, 502, 503, 504)), "terminal error")
                continue
            _require(row["stage"] == "ok" and row.keys() == BASE_FIELDS | body | {"status", "projection"}
                     and type(row["status"]) is int and row["status"] == 200 and row["size"] > 0
                     and _hashed(row["projection"]), "completion")
            if self.read is None:
                return row["projection"]
            raw = self.read(name)
            _require(_hash(raw) == row["projection"], "projection hash")
            return _decode(raw)
        raise ValueError("Incomplete retrieval after four attempts")

    def closed(self):
        _require(self.pos == len(self.events), "unexpected requests")


def _frame(frame):
    """Only the public pinned schema summary is needed. No schema files are opened."""
    source = _Sequence(frame["events"])
    for y in ("2022", "2023", "2024", "2025"):
        value = frame["counts"][y]
        actual = source.page("n-"+y, _phrase(y+"-01-01", y+"-12-31"), "idlist", 1)
        _require(type(value) is int and value >= 0 and actual == _hash(_encode(value)), "frame count")
    source.page("sample", _phrase("2018-01-01", "2018-01-07"), "core", 10)
    source.closed()
    _require(frame["sampled"] == 10 and _hashed(frame["exclusion"]) and
             all(type(n) is int and 0 < n <= 10 for n in frame["fields"].values()), "schema summary")
    return source.previous


def _ids(values, preprint=False):
    pattern = r"PPR[1-9][0-9]{0,10}" if preprint else r"[1-9][0-9]{0,10}"
    return (type(values) is list and all(type(v) is str and re.fullmatch(pattern, v) for v in values)
            and values == sorted(set(values)))


def _roster(source, name, query):
    page = source.page(name, query, "idlist", 1000)
    _require(type(page) is dict and page.keys() == {"size", "rows", "cursor"} and page["cursor"] == ""
             and type(page["size"]) is int and page["size"] >= 0 and _ids(page["rows"])
             and len(page["rows"]) == min(page["size"], 1000), "ID roster")
    return page["size"], set(page["rows"])


def _recover(source, day, count, observed):
    """Reconcile each truncated right subset separately, from the last split back."""
    rest = _phrase(day, day)
    parents = []
    for i, cutoff in enumerate(("2021-12-31", "2022-01-31", "2022-06-30")):
        name = f"split-{day}-{i}"
        term = f"CREATION_DATE:[1000-01-01 TO {cutoff}]"
        size, left = _roster(source, name+"-a", rest+" AND "+term)
        rest += " NOT "+term
        remaining, right = _roster(source, name+"-b", rest)
        _require(size == len(left) and size+remaining == count and not left & right,
                 "creation split")
        parents.append((count, observed, left))
        if remaining == len(right):
            for previous, sample, part in reversed(parents):
                _require(not part & right, "overlap across creation splits")
                right.update(part)
                _require(len(right) == previous and sample <= right, "creation subset drift")
            return right
        count, observed = remaining, right
    raise ValueError("Unresolved creation-date split")


def _windows(source, year_count, stop):
    """Traverse calendar requests, then reconstruct all internal nodes from leaves."""
    _require(stop["stop"] == "single day exceeds ID limit" and len(stop["events"]) == 12
             and _encode(source.events[:12]) == _encode(stop["events"]), "original stop")
    pending = [(date(2022, m, 1), date(2022, m, monthrange(2022, m)[1])) for m in range(12, 0, -1)]
    leaves, parents, prefix = [], [], {}
    known = set()
    while pending:
        lo, hi = pending.pop()
        name = f"ids-{lo}-{hi}"
        count, codes = _roster(source, name, _phrase(lo, hi))
        if source.pos <= 12:
            prefix[name] = [count, len(codes)]
        if count > 500 and lo < hi:
            mid = date.fromordinal((lo.toordinal()+hi.toordinal())//2)
            pending.extend(((date.fromordinal(mid.toordinal()+1), hi), (lo, mid)))
            parents.append((lo, hi, count, codes))
            continue
        if count > 1000:
            codes = _recover(source, lo, count, codes)
        _require(len(codes) == count and not known & codes, "duplicate or lost annual ID")
        known.update(codes)
        if codes:
            leaves.append((lo, hi, sorted(codes, key=int)))
    _require(len(prefix) == 6 and prefix["ids-2022-01-01-2022-01-01"][0] > 1000
             and _encode(prefix) == _encode(stop["pages"]), "prefix pages")
    _require(len(known) == year_count, "annual census")
    for lo, hi, n, observed in parents:
        complete = {k for start, end, ids in leaves if lo <= start and end <= hi for k in ids}
        _require(len(complete) == n and observed <= complete, "calendar subset drift")
    return leaves


def _check_row(row, lo, hi):
    _require(type(row) is dict and row.keys() == FIELDS, "core allowlist")
    _require(_ids([row["number"]]) and _ids(row["links"], True) and _ids(row["others"], True),
             "core identifiers")
    _require(all(row[k] == "" or _hashed(row[k]) for k in ("title", "doi", "venue"))
             and (not row["literal"] or row["title"]), "opaque fields")
    _require(type(row["year"]) is int and 1000 <= row["year"] <= 9999
             and all(type(row[k]) is bool for k in ("ambiguous", "literal", "elife")), "core flags")
    # The catalog year is not necessarily the year of first publication.
    for field in ("date", "indexed", "electronic"):
        stamp = row[field]
        try:
            valid = stamp == "" or date.fromisoformat(stamp).isoformat() == stamp
        except (ValueError, TypeError):
            valid = False
        _require(valid, "ISO date")
    _require(str(lo) <= row["date"] <= str(hi), "membership date")


def _core(source, leaves):
    projected = []
    for start, end, keys in leaves:
        name = f"core-{start}-{end}"
        direct = len(keys) > 500
        _require(not direct or start == end, "oversized core interval")
        size = 80 if direct else 500
        for i in range(0, len(keys), size):
            expected = keys[i:i+size]
            if direct:
                query = "SRC:MED AND (EXT_ID:"+" OR EXT_ID:".join(expected)+")"
                page = source.page(f"{name}-{i}", query, "core", size)
            else:
                page = source.page(name, _phrase(start, end), "core", size)
            _require(type(page) is list and len(page) == len(expected), "core coverage")
            for row, key in zip(page, expected, strict=True):
                _check_row(row, start, end)
                _require(row["number"] == key, "core membership or order")
                projected.append(row)
    return projected


def replay(frame, stop, log, collection, load):
    """Reconstruct the public summary from the expected requests and private pages."""
    try:
        source = _Sequence(log, load)
        source.previous = _frame(frame)
        leaves = _windows(source, frame["counts"]["2022"], stop)
        rows = _core(source, leaves)
        source.closed()
        result = dict(frame=_hash(_encode(frame)), bins=len(leaves), projections=_hash(_encode(rows)),
                      count=len(rows), requests=dict(Counter(e["stage"] for e in log)),
                      log=_hash(_encode(log)))
        _require(_encode(result) == _encode(collection), "collection summary")
        return result, source.names
    except (KeyError, TypeError, IndexError, RecursionError, OverflowError):
        raise ValueError("Invalid lag audit input") from None


def _direct(path):
    _require(not path.is_symlink() and not getattr(path, "is_junction", lambda: False)(),
             "indirect path")


def _read(path):
    _direct(path)
    _require(path.is_file(), "missing file")
    return path.read_bytes()


def verify_closed():
    """Read only a completed capture. Return its public summary or raise."""
    def public(name, pinned=None):
        raw = _read(HERE/name).replace(b"\r\n", b"\n")
        _require(pinned is None or _hash(raw) == pinned, "frozen input")
        return _decode(raw)

    collection = public("lag_collection.json")
    frame = public("lag_frame.json", FRAME)
    stop = public("day_stop.json", DAY_STOP)
    log = public("lag_log.json")
    _require(collection["log"] == _hash(_encode(log)) and collection["frame"] == FRAME,
             "public receipt binding")
    _direct(CACHE.parent)
    _direct(CACHE)
    _require(_read(CACHE/"attempts.jsonl") == b"".join(map(_encode, log)), "private log binding")
    result, names = replay(frame, stop, log, collection, lambda name: _read(CACHE/(name+".json")))
    _require({p.name for p in CACHE.iterdir()} == {"attempts.jsonl"} | {n+".json" for n in names},
             "unexpected cache entries")
    return result


if __name__ == "__main__":
    print(json.dumps(verify_closed(), sort_keys=True))
