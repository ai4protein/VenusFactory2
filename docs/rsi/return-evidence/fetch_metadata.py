"""One low-rate primary index query per batch, then read only from the receipts."""
from collections import Counter
import json
import re
import sys

from archive_client import HERE, document, home, need, pack, put, read, request_one, sha, url, verify_log
import article_numbers as schema
import calendar_days as days

WIDTH = 72
FAULTS = {"error", "errMsg", "errors", "errorMessage"}
LISTING = "6fbf02a63b46230207ae72892fcc8787a1b8b8dd496458dbe87678a9e18ed7dc"
CODE = ("METADATA.md", "fetch_metadata.py", "test_fetch_metadata.py")
LOCK = HERE / "metadata.lock"
STATUS = HERE / "received.json"


def frame(key):
    """Replay the calendar and its exact sampling order, without using the network."""
    record = document(days.PUBLIC, key)
    need(record["schema"] == LISTING and record["plan"] == schema.SOURCE)
    need(read(schema.PIN, LISTING) == schema.spec())
    sample = document(home() / "calendar.json", record["private"])
    need(0 < len(sample) == record["kept"] <= 28800)
    folder = home() / "dates"
    trace, pages = [], []
    for i, day in enumerate(days.dates()):
        pages.append((day, schema.list_day(i, day, folder, False, trace)))
    verify_log(folder, trace)
    need(pack(trace) == pack(record["trace"]) and len(pages) == 240)
    need([[d, len(v), sha(pack(v))] for d, v in pages] == record["coverage"])
    chosen, counts, repeated = days.choose(pages)
    need(repeated == record["repeated"] and counts == record["months"])
    need(sum(row["available"] for row in counts.values()) == record["available"])
    need(pack(chosen) == pack(sample))
    return sample


def groups(sample):
    need(len(sample) == len({number for number, _ in sample}) and 0 < len(sample) <= 28800)
    for start in range(0, len(sample), WIDTH):
        yield sample[start:start + WIDTH]


def query(numbers):
    need(0 < len(numbers) <= WIDTH and len(set(numbers)) == len(numbers))
    need(all(isinstance(x, str) and re.fullmatch("[1-9][0-9]{0,10}", x) for x in numbers))
    return "SRC:MED AND (" + " OR ".join("EXT_ID:" + x for x in numbers) + ")"


def prepare(sample):
    for i, chunk in enumerate(groups(sample)):
        ids = [number for number, _ in chunk]
        expression = query(ids)
        uri = url(expression, "core", len(ids))
        label = f"set-{i:03}-00"
        yield label, chunk, uri


def spec(key, sample):
    queries = [[name, len(group), sha(pack(group)), sha(uri.encode())] for name, group, uri in prepare(sample)]
    return pack(dict(enumeration=key, n=len(sample), width=WIDTH, files={k: sha(read(HERE / k)) for k in CODE},
                     batches=queries))


def items(payload, expected):
    result = json.loads(payload)
    need(type(result) is dict and FAULTS.isdisjoint(result), "service error")
    req = result.get("request", {})
    need(req.get("queryString") == query(expected), "unexpected query")
    need(req.get("resultType", "").lower() == "core" and req.get("pageSize") == len(expected), "core request")
    need(req.get("cursorMark") == "*" and req.get("synonym", False) is False)
    total = result.get("hitCount")
    need(type(total) is int and 0 <= total <= len(expected), "hit count")
    rows = result.get("resultList", {}).get("result", [])
    need(type(rows) is list and len(rows) == total, "incomplete page")
    indexed = {}
    for row in rows:
        need(type(row) is dict and row.get("source") == "MED" and row.get("id") == row.get("pmid"))
        number = row["id"]
        need(number in expected and number not in indexed, "unknown or duplicate")
        indexed[number] = row
    return [indexed[x] for x in expected if x in indexed]


def enough(n, returned):
    need(type(n) is int and type(returned) is int and 0 < n <= 28800 and 0 <= returned <= n)
    return 200 * returned >= 199 * n


def batches(sample, online, trace, getter=request_one):
    directory = home() / "sets"
    for name, selected, link in prepare(sample):
        payload = getter(directory, name, link, online, trace)
        result = items(payload, [k for k, _ in selected])
        calendar = dict(selected)
        yield name, selected, [(row["id"], calendar[row["id"]], row) for row in result]


def inspect(plan, online):
    key = document(LOCK, plan)["enumeration"]
    sample = frame(key)
    need(read(LOCK, plan) == spec(key, sample))
    directory = home() / "sets"
    if online and not directory.exists():
        directory.mkdir()
    recovered, trace, ledger = [], [], []
    received, lost = Counter(), Counter()
    for name, selected, result in batches(sample, online, trace):
        returned = [(number, d) for number, d, _ in result]
        known = set(returned)
        absent = [(number, d) for number, d in selected if (number, d) not in known]
        need(len(selected) == len(known) + len(absent))
        received.update(d[:4] for _, d in returned)
        lost.update(d[:4] for _, d in absent)
        ledger.append([name, len(returned), sha(pack(returned)), sha(pack(absent))])
        recovered.extend(returned)
        if len(ledger) == 1 or len(ledger) % 10 == 0:
            print("batches", len(ledger), "attempts", len(trace), "located", len(recovered), flush=True)
    verify_log(directory, trace)
    n = len(recovered)
    need(n == sum(received.values()) == len(set(recovered)) and n + sum(lost.values()) == len(sample))
    need(trace[0][0]["utc"] > document(days.PUBLIC, key)["trace"][-1][1]["utc"])
    return dict(plan=plan, requested=len(sample), located=n, missing=len(sample) - n, rows=sha(pack(recovered)),
                received=received, absent=lost, batches=ledger, trace=trace, eligible=enough(len(sample), n))


def verified(key):
    """Yield archive rows to downstream readers, checking every page and attempt again."""
    status = document(STATUS, key)
    need(status["eligible"] is True)
    meta = document(LOCK, status["plan"])
    sample = document(home() / "calendar.json", document(days.PUBLIC, meta["enumeration"])["private"])
    need(read(LOCK) == spec(meta["enumeration"], sample))
    trace, observed, ledger = [], [], []
    for name, selected, result in batches(sample, False, trace):
        current = [(k, day) for k, day, _ in result]
        absent = [(k, day) for k, day in selected if (k, day) not in current]
        ledger.append([name, len(current), sha(pack(current)), sha(pack(absent))])
        observed.extend(current)
        yield from result
    verify_log(home() / "sets", trace)
    need(ledger == status["batches"] and pack(trace) == pack(status["trace"]))
    need(len(observed) == status["located"] and sha(pack(observed)) == status["rows"])
    need(enough(len(sample), len(observed)))


def run(args):
    need(len(args) == 2 and args[0] in ("--plan", "--fetch", "--record", "--check"))
    op, value = args
    if op != "--check":
        need(not STATUS.exists())
    if op == "--plan":
        need(not (home() / "sets").exists())
        body = spec(value, frame(value))
        print("batches", len(json.loads(body)["batches"]), "metadata", put(LOCK, body))
        return
    out = inspect(value, op == "--fetch")
    if op != "--fetch":
        put(STATUS, pack(out), op == "--record")
    print("located", out["located"], "lost", out["missing"], "eligible", out["eligible"], "public", sha(pack(out)))


if __name__ == "__main__":
    run(sys.argv[1:])
