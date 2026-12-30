"""Independent availability check using PMC's public Open Data edition of JATS."""

from collections import defaultdict, Counter
import json
import re
import sys
import threading
import time
from urllib import request

from access_xml import LIMIT, SPACE, Reader, inspect
from format_pilot import project, select, summary
from identity import key
from screen import load
from transport import HERE, RefuseRedirect, digest, lines, need, pack, write

ROOT = "https://pmc-oa-opendata.s3.amazonaws.com/"
LOCK = HERE / "cloud.lock"
LOG = HERE / "cloud.jsonl"
OUT = HERE / "cloud.json"


def location(article):
    need(re.fullmatch("PMC[1-9][0-9]*", article))
    version = article + ".1"
    return ROOT + version + "/" + version + ".xml"


def download(article):
    url = location(article)
    req = request.Request(
        url,
        headers={"User-Agent": "VenusFactory2-CitationResearch/1.0", "Accept-Encoding": "identity"},
    )
    with request.build_opener(RefuseRedirect).open(req, timeout=50) as r:
        need(r.status == 200 and r.geturl() == url, "endpoint changed")
        return r.read(LIMIT + 1)


class CloudReader(Reader):
    """Same scheduler and parser, different base URL and request commitments."""

    def __init__(self, log, records, project, request_fn=download):
        self.log, self.project, self.fetch = log, project, request_fn
        self.lock = threading.Lock()
        self.throttle = threading.Lock()
        self.next_start = time.monotonic() + SPACE
        self.bindings = {i: key(location(v["c"])) for i, v in records.items()}
        need(len(set(self.bindings.values())) == len(records))
        self.records = records
        self.done, current, self.count, self.halted = inspect(lines(log), self.bindings, True)
        need(not self.halted, "previous access halt")
        for i in sorted(current):
            self.finish(i, "interrupted", status=None)


def subset(pool):
    reserved = select(pool)
    first = {r["cluster"]: r for r in reserved.values()}
    early = set(range(16))
    later = set(range(32, 48))
    by = defaultdict(list)
    for r in pool:
        j = r["cluster"]
        if (
            j in first
            and r["c"] != first[j]["c"]
            and (r["date"][:4] < "2021") == (first[j]["date"][:4] < "2021")
        ):
            by[j].append(r)
    rows = [
        min(by[reserved[t]["cluster"]], key=lambda r: key("open-data-format-01/" + r["i"]))
        for t in sorted(early | later)
    ]
    need(len({r["cluster"] for r in rows}) == 32)
    need(not {r["c"] for r in rows}.intersection(r["c"] for r in reserved.values()))
    return dict(enumerate(rows))


def lock(rows):
    files = (
        "CLOUD.md",
        "open_data.py",
        "access_xml.py",
        "format_pilot.py",
        "markup.py",
        "transport.py",
        "FORMAT.md",
        "format.lock",
        "screening.json",
        "screen.py",
        "identity.py",
    )
    return dict(
        method={n: digest((HERE / n).read_bytes()) for n in files},
        requests=digest(pack([key(location(row["c"])) for row in rows.values()])),
    )


def analyze():
    audit = json.loads(LOCK.read_bytes())
    events = lines(LOG)
    records, _, _, _ = inspect(events)
    need(set(records) == set(range(32)))
    ordered = [records[i] for i in range(32)]
    need(digest(pack([r["request"] for r in ordered])) == audit["requests"])
    return dict(
        ledger=digest(LOG.read_bytes()),
        methods=digest(LOCK.read_bytes()),
        events=Counter(r["event"] for r in events),
        early=summary(ordered[:16]),
        late=summary(ordered[16:]),
        all=summary(ordered),
    )


if __name__ == "__main__":
    need(sys.argv[1:] in (["--freeze"], ["--read"], ["--verify"]))
    if sys.argv[1] != "--verify":
        rows = subset(load())
        if sys.argv[1] == "--freeze":
            need(not LOG.exists() and not OUT.exists())
            write(LOCK, lock(rows))
            print("reserved additional articles", len(rows))
            sys.exit(0)
        need(LOCK.read_bytes() == pack(lock(rows)) and not OUT.exists())
        CloudReader(LOG, rows, project).run(list(rows))
        write(OUT, analyze())
    data = analyze()
    need(OUT.read_bytes() == pack(data))
    print("availability", data["all"], data["events"])
