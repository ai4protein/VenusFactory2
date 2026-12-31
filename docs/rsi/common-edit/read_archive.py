"""Use the original three complete packets and lower the load of the remaining requests."""
from datetime import datetime
import json
import sys
import time

import fetch_archive as base
from literature_http import HERE, address, consistent, document, home, need, pack, put, read, receive, sha, utc, network, LIMIT

PREFIX = "3854bac6c1caf7a56f22362b0af32add33817a320b4d0b0b262219c3daf7a9f7"
PLAN = "01f4f939d6dee734bc559bfe0d46b87a9e29b46fbe4de83a9eae1289f148d894"
LOCK = HERE / "requested_halves.lock"
STATUS = HERE / "recovered.json"


def original():
    need(read(base.PLAN, PLAN) == base.spec())
    sample = base.chosen()
    folder = home() / "metadata"
    files = [[p.name, sha(read(p))] for p in sorted(folder.iterdir())]
    need(len(files) == 24 and sha(pack(files)) == PREFIX)
    jobs = list(base.requests(sample))
    records, trace = [], []
    for key, packet, url in jobs[:3]:
        raw, entries = receive(folder, key, url, False)
        trace.extend(entries)
        records.append((key, packet, base.verify(raw, packet)))
    key, packet, url = jobs[3]
    for n in (1, 2, 3):
        stem = folder / f"{key}-{n}"
        start, end = [document(stem.with_suffix(ext)) for ext in (".start", ".end")]
        need(start["request"] == sha(url.encode()) and start["attempt"] == n and start["key"] == key)
        need(end["start"] == sha(pack(start)) and end["result"] == "temporary" and end["status"] == 500)
        need(end["bytes"] == len(read(stem.with_suffix(".bin"), end["body"])))
        trace.append([start, end])
    need([z["status"] for a, z in trace] == [500, 200, 200, 500, 200, 500, 500, 500])
    consistent(folder, trace)
    return jobs, records, trace


def halves(jobs):
    need(len(jobs) == 80)
    for j, (name, packet, _) in enumerate(jobs[3:], 3):
        need(name == f"xml-{j:03}" and len(packet) == len(set(packet)) == 100)
        for k in (0, 1):
            block = packet[k * 50:k * 50 + 50]
            url = address("efetch", {"db": "pubmed", "id": ",".join(block), "retmode": "xml"})
            yield f"xml-{2 * j + k:04}", block, url


def spec():
    jobs = original()[0]
    files = {n: sha(read(HERE / n)) for n in ("read_archive.py", "test_read_archive.py", "INTERRUPTED.md")}
    return pack(dict(prior=PLAN, prefix=PREFIX, files=files, calls=[sha(x.encode()) for _, _, x in halves(jobs)]))


def lag(start, prior):
    return (datetime.fromisoformat(start) - datetime.fromisoformat(prior)).total_seconds()


def subsequent(folder, key, packet, url, online):
    need(folder.resolve() == folder and folder.is_dir() and len(packet) == 50)
    trace = []
    for n, delay in enumerate((10, 60, 120), 1):
        stem = folder / f"{key}-{n}"
        before, body, after = [stem.with_suffix(k) for k in (".start", ".bin", ".end")]
        if not before.exists():
            need(online and not body.exists() and not after.exists(), "missing receipt")
            time.sleep(delay + 0.25)
            start = dict(key=key, request=sha(url.encode()), attempt=n, utc=utc())
            put(before, pack(start))
            state, status, raw = network(url)
            actual = put(body, raw)
            put(after, pack(dict(start=sha(pack(start)), status=status, result=state,
                                 utc=utc(), bytes=len(raw), body=actual)))
        need(after.exists() and body.exists(), "incomplete receipt")
        start = document(before)
        end = document(after)
        need(start["attempt"] == n and start["key"] == key and start["request"] == sha(url.encode()))
        need(end["start"] == sha(pack(start)))
        data = read(body, end["body"])
        need(len(data) == end["bytes"])
        trace.append([start, end])
        if end["result"] == "ok":
            need(end["status"] == 200 and len(data) <= LIMIT)
            return base.verify(data, packet), trace
        need(end["result"] in ("temporary", "short", "empty", "connection"), "terminal receipt")
        need(end["status"] not in (401, 403, 429))
        need(not any(k in data[:5000].lower() for k in (
            b"quota", b"too many requests", b"denied", b"forbidden", b"rate limit", b"blocked")), "denied")
    raise ValueError("retrieval halted after three unsuccessful attempts")


def records(jobs, initial, whole, online):
    folder = home() / "halves"
    if online:
        folder.mkdir(exist_ok=True)
        need(lag(utc(), whole[-1][1]["utc"]) >= 600)
    for key, packet, docs in initial:
        yield key, packet, docs
    log = []
    altered = iter(halves(jobs))
    for name, expected, _ in jobs[3:]:
        docs = {}
        order = []
        for _ in (0, 1):
            key, packet, url = next(altered)
            merged, entries = subsequent(folder, key, packet, url, online)
            for begin, end in entries:
                previous = (log or whole)[-1][1]
                wait = {1: 10, 2: 60, 3: 120}[begin["attempt"]] if log else 600
                need(lag(begin["utc"], previous["utc"]) >= wait)
                log.append([begin, end])
            order.extend(packet)
            docs.update(merged)
        need(order == expected and set(docs) == set(expected))
        yield name, order, docs
    need(next(altered, None) is None)
    consistent(folder, log)
    whole.extend(log)


def summary(online, key, verbose=False):
    need(read(LOCK, key) == spec())
    jobs, initial, trace = original()
    result = []
    for name, ids, docs in records(jobs, initial, trace, online):
        need(len(ids) == len(docs) == 100 and set(ids) == set(docs))
        result.append([name, sha(pack(ids)), sha(pack(list(docs)))])
        if verbose:
            print("verified packet", name, len(docs), flush=True)
    need(len(result) == 80)
    return pack(dict(lock=key, attempts=trace, tables=result, requests=len(trace),
                     success=sum(a["status"] == 200 for _, a in trace), original_files=PREFIX))


def run(args):
    area = home() / "halves"
    need(args and args[0] in ("--plan", "--fetch", "--record", "--check"))
    if args[0] == "--plan":
        need(len(args) == 1 and not area.exists() and not STATUS.exists())
        print("recovery", put(LOCK, spec()))
        return
    need(len(args) == 2)
    online = args[0] == "--fetch"
    need(not online or not STATUS.exists())
    result = summary(online, args[1], True)
    if not online:
        put(STATUS, result, args[0] == "--record")
    print("retrieval", sha(result), "attempts", json.loads(result)["requests"])


if __name__ == "__main__":
    run(sys.argv[1:])
