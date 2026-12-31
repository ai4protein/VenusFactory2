"""Second route to article identity from NCBI PubMed bibliographic summaries.

Only public numeric identifiers are sent. The second service indexes many of
the same records, so agreement here checks linkage, not independent annotation.
"""
from datetime import datetime, timezone
import json
import sys
import time
import urllib.parse
import urllib.request

import article_links as first
import expanded_inputs as a
import index_inputs as i
import public_links as links

BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?"
WIDTH = 80
LIMIT = 3 * 1024 * 1024
INTERVAL = 1.5
TRIALS = 3
TIMEOUT = 50
FILES = ("EXPANSION.md", "index_inputs.py", "expanded_inputs.py", "public_links.py",
         "article_links.py", "summary_links.py")


def folder():
    return a.folder() / "pubmed"


def jobs(numbers):
    i.need(numbers and len(set(numbers)) == len(numbers))
    for start in range(0, len(numbers), WIDTH):
        batch = numbers[start:start + WIDTH]
        query = dict(db="pubmed", id=",".join(i.accession(n) for n in batch),
                     retmode="json", tool="VenusFactory2-literature-review")
        yield dict(name=f"med-{start:04d}", numbers=batch, url=BASE + urllib.parse.urlencode(query))


def plan():
    documents, origin = first.extracted()
    requests = list(jobs(first.numbers(documents)))
    code = {name: i.sha(i.read(i.HERE / name)) for name in FILES}
    data = i.pack(dict(origin=origin, order=i.sha(i.pack(requests)), size=len(requests),
                       service=BASE, width=WIDTH, spacing=INTERVAL, timeout=TIMEOUT,
                       limit=LIMIT, trials=TRIALS, files=code))
    return documents, requests, data


def parse(raw, job):
    i.need(0 < len(raw) <= LIMIT)
    result = json.loads(raw)["result"]
    uids = result["uids"]
    i.need(len(uids) == len(set(uids)) and set(uids) <= set(job["numbers"]))
    i.need(set(result) == {"uids", *uids})
    good = {}
    for number in uids:
        info = result[number]
        if "error" in info:
            continue
        i.need(info["uid"] == number)
        good[number] = {k: info.get(k) for k in
                        ("uid", "title", "issn", "essn", "source", "pubdate", "articleids", "authors")}
    return good


def get(job):
    i.need(job["url"] == next(jobs(job["numbers"]))["url"])
    request = urllib.request.Request(job["url"], headers={
        "User-Agent": "VenusFactory2-Literature-Validation/1.0", "Accept-Encoding": "identity"})
    with urllib.request.build_opener(links.SiteOnly).open(request, timeout=TIMEOUT) as f:
        i.need(f.status == 200 and f.geturl() == job["url"])
        return f.read(LIMIT + 1)


def log(row):
    with (folder() / "activity.jsonl").open("ab") as output:
        output.write(i.pack(dict(row, time=datetime.now(timezone.utc).isoformat())))


def path(job, n):
    return folder() / (job["name"] + f"-{n}.json")


def attempt(job, n):
    dest = path(job, n)
    i.need(not dest.exists())
    event = dict(key=job["name"], url=i.sha(job["url"].encode()), attempt=n)
    log(dict(event, phase="begin"))
    try:
        data = get(job)
    except Exception as e:
        status = getattr(e, "code", None)
        if hasattr(e, "close"):
            e.close()
        log(dict(event, phase="failed", category=type(e).__name__, http=status))
        print("failed", job["name"], n, type(e).__name__, status)
        if status in (400, 401, 403, 404, 429):
            raise RuntimeError("service stopped") from None
        return False
    i.store(dest, data, True)
    event.update(digest=i.sha(data), size=len(data))
    try:
        summaries = parse(data, job)
    except Exception as ex:
        log(dict(event, phase="invalid", category=type(ex).__name__))
        raise RuntimeError("invalid reply retained") from None
    log(dict(event, phase="ok", rows=len(summaries)))
    return True


def read_job(job, row):
    i.need(row["url"] == i.sha(job["url"].encode()) and row["key"] == job["name"])
    i.need(type(row["attempt"]) is int and 1 <= row["attempt"] <= TRIALS)
    data = i.read(path(job, row["attempt"]), row["digest"])
    values = parse(data, job)
    i.need(row["size"] == len(data) and row["rows"] == len(values))
    return values


def history():
    raw = i.read(folder() / "activity.jsonl")
    return [json.loads(s) for s in raw.splitlines()], i.sha(raw)


def load(pin):
    docs, tasks, lock = plan()
    i.need(i.read(folder() / "query.lock", pin) == lock)
    events, digest = history()
    answers, kinds = first.request_records(events, tasks, TRIALS)
    all_rows = {}
    for job in tasks:
        if job["name"] in answers:
            result = read_job(job, answers[job["name"]])
            i.need(all_rows.keys().isdisjoint(result))
            all_rows.update(result)
    return docs, all_rows, dict(events=digest, outcomes=kinds, table=i.sha(i.pack(all_rows)))


def run(args):
    _, tasks, lock = plan()
    target = folder() / "query.lock"
    if args == ["--plan"]:
        i.need(folder().resolve() == folder())
        folder().mkdir()
        i.store(target, lock, True)
        print("groups", len(tasks), "pin", i.sha(lock))
        return
    i.need(len(args) == 2 and args[0] in ("--probe", "--complete") and i.read(target, args[1]) == lock)
    events = history()[0] if (folder() / "activity.jsonl").exists() else []
    if args[0] == "--probe":
        tasks = tasks[:1]
    success = 0
    for job in tasks:
        old = [r for r in events if r["key"] == job["name"]]
        ok = [k for k in old if k["phase"] == "ok"]
        count = sum(r["phase"] == "begin" for r in old)
        i.need(count * 2 == len(old) and len(ok) <= 1)
        if ok:
            read_job(job, ok[0])
            success += 1
            continue
        for n in range(count + 1, TRIALS + 1):
            time.sleep(INTERVAL if n == 1 else n * 6)
            if attempt(job, n):
                success += 1
                break
        if success % 10 == 0:
            print("finished", success, job["name"])
    print("completed", success, "of", len(tasks))


if __name__ == "__main__":
    run(sys.argv[1:])
