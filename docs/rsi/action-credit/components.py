"""Audit co-listings in the publication column of an unchanged snapshot."""
from collections import Counter
import gzip
from hashlib import sha256
import json
import re
from urllib.request import urlopen

import index_frame as f
from index_frame import require
import scope_sample as s

CACHE = f.PRIVATE/"linkage"
GROUPS = CACHE/"groups.json"


def groups(stream):
    fields = next(stream, b"").lower().rstrip().split(b"\t")
    pos, = [i for i, x in enumerate(fields) if x.strip().startswith(b"pubmed")]
    numbers, edges = set(), set()
    for line in stream:
        fields = line.split(b"\t", pos+1)
        require(len(fields) == pos+2, "Incomplete field")
        row = {token.strip() for token in fields[pos].split(b",")}
        require(all(re.fullmatch(rb"[1-9][0-9]{0,9}", key) for key in row), "Bad number")
        member = sorted((k.decode("ascii") for k in row), key=int)
        numbers.update(member)
        edges.update((member[0], other) for other in member[1:])
    return numbers, connected(edges)


def connected(edges):
    parent = {}

    def root(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a,b in edges:
        parent.setdefault(a,a)
        parent.setdefault(b,b)
        x, y = sorted((root(a),root(b)), key=int)
        if x != y:
            parent[y] = x
    result = {}
    for item in sorted(parent,key=int):
        result.setdefault(root(item),[]).append(item)
    return list(result.values())


def load(path):
    return json.loads(path.read_bytes())


def fetch():
    expected = load(f.HERE/"index_capacity.json")["log"][-1]
    CACHE.mkdir(exist_ok=True)
    log = CACHE/"receipts.jsonl"
    require(not GROUPS.exists() and not CACHE.is_symlink(), "Existing or indirect cache")
    events = [json.loads(x) for x in log.read_bytes().splitlines()] if log.exists() else []
    require(len(events) in (0,2,4) and all(r["stage"] == "failed" and
            r["error"] != "ValueError" and r.get("status") not in (401,403,404)
            for r in events[1::2]), "Previous transfer unavailable or incomplete")

    def append(event):
        with log.open("ab") as fd:
            fd.write(f.encoded(dict(event, time=f.datetime.now(f.timezone.utc).isoformat())))

    event = dict(url=f.URL, attempt=len(events)//2+1, stage="started")
    append(event)
    try:
        with urlopen(f.URL, timeout=120) as response:
            require(response.status == 200 and response.geturl() == f.URL, "HTTP")
            body = f.Counted(response)
            with gzip.GzipFile(fileobj=body) as stream:
                nums, links = groups(stream)
        event.update(digest=body.hash.hexdigest(), bytes=body.n,
                     projected=sha256(f.encoded(sorted(nums,key=int))).hexdigest())
        require(all(event[k] == expected[k] for k in ("digest","bytes","projected")),
                "Snapshot changed")
        s.save(GROUPS, links)
        event.update(stage="success", linkage=s.key(GROUPS.read_bytes()))
    except Exception as error:
        event.update(stage="failed", error=type(error).__name__, status=getattr(error,"code",None))
        raise
    finally:
        append(event)


def evaluate(all_ids, links, old, sample):
    require(sample <= all_ids and not old & sample, "Nonexclusive survey")
    direct = (all_ids & old) | sample
    blocked, seen = set(), set()
    stats = {k:Counter(components=0, numbers=0, additional=0)
             for k in ("history","survey","both","unexposed")}
    for group in links:
        group = set(group)
        require(len(group) > 1 and not seen & group and group <= all_ids, "Malformed component")
        seen.update(group)
        category = ("unexposed","survey","history","both")[
            int(bool(group & sample)) + 2*int(bool(group & old))]
        extra = group-direct if category != "unexposed" else set()
        blocked.update(extra)
        stats[category].update(components=1,numbers=len(group),additional=len(extra))
    remaining = all_ids-direct-blocked
    return dict(components=stats, direct=len(direct), additional=len(blocked),
                remaining=len(remaining), isolated=len(all_ids)-len(seen),
                max_group=max(map(len,links),default=1), retained_isolated=len(remaining-seen),
                retained_groups=len(remaining-seen)+stats["unexposed"]["components"],
                retained_hash=s.key(f.encoded(sorted(remaining,key=int))))


def replay():
    frame = load(f.HERE/"index_capacity.json")
    log = [json.loads(x) for x in (CACHE/"receipts.jsonl").read_bytes().splitlines()]
    require(all(x["url"] == f.URL and x["attempt"] == j//2+1 for j,x in enumerate(log)),
            "Receipt mismatch")
    require(len(log) in (2,4,6) and [x["stage"] for x in log] ==
            ["started","failed"]*(len(log)//2-1) + ["started","success"], "No valid transfer")
    require(all(log[-1][k] == frame["log"][-1][k] for k in ("digest","bytes","projected"))
            and log[-1]["linkage"] == s.key(GROUPS.read_bytes()), "Linkage or source changed")
    sample, prior = s.roster()
    require(s.key(f.encoded(sample)) == load(f.HERE/"scope.json")["sample"], "Sample changed")
    info = evaluate(set(load(f.PRIVATE/"publications.json")),load(GROUPS),prior[0],set(sample))
    require(info["direct"] == frame["excluded"]+len(sample), "Historical count")
    return dict(info, attempts=log, terms=frame["terms"])


if __name__ == "__main__":
    import argparse
    flags = argparse.ArgumentParser()
    flags.add_argument("--fetch",action="store_true")
    if flags.parse_args().fetch:
        fetch()
    report = replay()
    s.save(f.HERE/"components.json",report)
    print(json.dumps(report, sort_keys=True))
