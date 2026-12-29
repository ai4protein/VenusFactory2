"""Count a separate abstract-indexed population. No scored records or stored text."""

from datetime import date
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
PRIOR = ROOT.parent / "citation-feedback"
sys.path.insert(0, str(PRIOR))
from inventory import BASE as TITLE_FRAME
from transport import API, Client, address, append, digest, lines, need, pack, stamp, write

PRIVATE = ROOT.parents[3] / "citation-handoff-input"
PREFIX, fields = TITLE_FRAME.split(" AND (TITLE:", 1)
EXCLUDE = "(TITLE:" + fields
SUBSET = f'{PREFIX} AND (ABSTRACT:"protein" OR ABSTRACT:"proteins") AND NOT {EXCLUDE}'
YEARS = tuple(range(2018, 2025))
LOG = ROOT / "count_requests.jsonl"
INDEX = ROOT / "numbers.jsonl"
FAIL = ROOT / "index_errors.jsonl"
BINDING = ROOT / "population.lock"
PIN = (ROOT / "POPULATION.md", Path(__file__).resolve(), PRIOR / "inventory.py", PRIOR / "transport.py")


def fingerprint():
    code = {str(p.relative_to(ROOT.parent).as_posix()): digest(p.read_bytes()) for p in PIN}
    return dict(files=code, years=list(YEARS), expression=SUBSET, scope="annual counts only")


def freeze():
    need(not any(f.exists() for f in (LOG, INDEX, FAIL, BINDING)))
    write(BINDING, fingerprint())
    print("Annual count protocol", seal())


def seal():
    data = BINDING.read_bytes()
    need(pack(fingerprint()) == data)
    return digest(data)


def expression(lo, hi):
    need(lo.year in YEARS and hi.year == lo.year and lo <= hi)
    return SUBSET + f" AND FIRST_PDATE:[{lo} TO {hi}]"


def size(raw, term):
    page = json.loads(raw)
    n = page.get("hitCount")
    need(type(n) is int and n >= 0)
    need(not page.get("errorMessage") and page["request"]["queryString"] == term)
    return n


def read_counts(access=None):
    key = seal()
    need(access is None or key == access)
    saved = lines(INDEX)
    need(len(saved) <= len(YEARS))
    client = Client(LOG) if access else None
    done = {}
    for j, y in enumerate(YEARS):
        term = expression(date(y, 1, 1), date(y, 12, 31))
        suffix = address(dict(query=term, resultType="idlist", format="json", pageSize=1))
        tag = digest((API + suffix).encode())
        if j < len(saved):
            row = saved[j]
        else:
            need(client is not None and tag not in {v["query"] for v in lines(LOG) if v["event"] == "ok"})
            raw = client.get(suffix, 100_000)
            try:
                count = size(raw, term)
            except Exception as exc:
                append(FAIL, dict(utc=stamp(), year=y, query=tag, response=digest(raw), issue=type(exc).__name__))
                raise
            row = dict(utc=stamp(), year=y, query=tag, count=count, response=digest(raw))
            append(INDEX, row)
            print("year", y, "n", count, flush=True)
        need(row["year"] == y and row["query"] == tag)
        need(type(row["count"]) is int and row["count"] >= 0)
        done[y] = row["count"]
    verify_requests(lines(LOG), [(r["query"], r["response"]) for r in lines(INDEX)])
    need(len(lines(INDEX)) == len(done) == len(YEARS) and seal() == key)
    return done


def verify_requests(events, entries):
    """Reconcile every reservation and terminal event in acquisition order."""
    pending = None
    seen = set()
    receipts = []
    for event in events:
        pair = (event["query"], event["attempt"])
        if event["event"] == "start":
            q, i = pair
            need(pending is None and pair not in seen and type(i) is int and 1 <= i <= 3)
            need(i == 1 or (q, i - 1) in seen)
            seen.add(pair)
            pending = pair
        else:
            need(pair == pending and event["event"] in ("ok", "interrupted", "failed"))
            pending = None
            need(event.get("status") not in (401, 403, 429))
            if event["event"] == "ok":
                receipts.append((event["query"], event["digest"]))
    need(pending is None and receipts == entries and len(entries) == len(set(q for q, _ in entries)))
    need({q for q, _ in seen} == {q for q, _ in entries})


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["--freeze"]:
        freeze()
    elif args == ["--check"]:
        print("verified counts", read_counts())
    elif len(args) == 2 and args[0] == "--count":
        print("total records", sum(read_counts(args[1]).values()))
    else:
        raise SystemExit("Use --freeze, --check or --count with the committed digest")
