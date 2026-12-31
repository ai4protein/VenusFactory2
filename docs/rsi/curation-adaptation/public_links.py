"""Obtain Europe PMC title matches using public citations only.

Network access is confined to get(). Every attempt is recorded locally. A
failed lookup can be retried, never replaced by choosing another article.
"""
from datetime import datetime, timezone
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

import expanded_inputs as a
import index_inputs as i

API = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?"
SOURCE = "409dda9849f8461d8fcfaa8920d8e1f5f297e5f686ef01958fb014e98567b60c"
PAGES = 1000
FREQUENCY = 1.1
TIMEOUT = 45
LIMIT = 6 * 1024 * 1024
TRIALS = 3


def planned(rows):
    for name, width in (("Genia", 10), ("ProGene", 60)):
        group = [r for r in rows if r["group"] == name]
        for j in range(0, len(group), width):
            batch = group[j:j + width]
            if name == "Genia":
                parts = [a.ascii_words(x["title"]) for x in batch]
                q = ['TITLE:"' + " ".join(t[:10]) + '"' for t in parts if len(t) >= 6]
            else:
                q = ["EXT_ID:" + i.accession(r["number"]) for r in batch]
            i.need(q and len(q) <= width)
            query = "SRC:MED AND (" + " OR ".join(q) + ")"
            url = API + urllib.parse.urlencode(dict(query=query, resultType="lite", pageSize=PAGES, format="json"))
            i.need(len(url) < 3400)
            yield dict(name=f"{name}-{j:04d}", url=url,
                       indexes=[r["index"] for r in batch], group=name, query=query)


def schedule():
    rows = a.sources()
    i.need(i.sha(i.pack(rows)) == SOURCE)
    jobs = list(planned(rows))
    i.need(len(jobs) == len({r["name"] for r in jobs}) == 256)
    return rows, jobs


def inventory(jobs):
    return dict(jobs=len(jobs), order=i.sha(i.pack(jobs)), api=API, source=SOURCE,
                software={t: i.sha(i.read(i.HERE / t)) for t in
                          ("EXPANSION.md", "index_inputs.py", "expanded_inputs.py", "public_links.py")},
                timeout=TIMEOUT, spacing=FREQUENCY, maximum=TRIALS, page_size=PAGES, bytes_limit=LIMIT)


def folder():
    return a.folder() / "links"


def validate(raw, job):
    obj = json.loads(raw)
    i.need(obj["request"]["queryString"] == job["query"], "returned query")
    results = obj["resultList"]["result"]
    i.need(type(results) is list and obj["hitCount"] == len(results) <= PAGES, "incomplete")
    identifiers = [i.accession(r["id"]) for r in results if r["source"] == "MED"]
    i.need(len(identifiers) == len(set(identifiers)) == len(results), "non-MED or duplicate")
    return results


class SiteOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url, code, "redirect", headers, fp)


def get(url):
    i.need(url.startswith(API))
    request = urllib.request.Request(url, headers={"User-Agent": "VenusFactory2-Literature-Validation/1.0",
                                                  "Accept-Encoding": "identity"})
    with urllib.request.build_opener(SiteOnly).open(request, timeout=TIMEOUT) as f:
        i.need(f.status == 200 and f.geturl() == url, "service")
        return f.read(LIMIT + 1)


def log(record):
    record["time"] = datetime.now(timezone.utc).isoformat()
    with (folder() / "activity.jsonl").open("ab") as f:
        f.write(i.pack(record))


def attempt(job, count):
    key = job["name"]
    path = folder() / f"{key}-{count}.json"
    i.need(not path.exists())
    record = dict(key=key, attempt=count, url=i.sha(job["url"].encode()))
    log(dict(**record, phase="begin"))
    try:
        data = get(job["url"])
    except Exception as e:
        code = getattr(e, "code", None)
        if hasattr(e, "close"):
            e.close()
        log(dict(**record, phase="failed", category=type(e).__name__, http=code))
        print("failed", key, count, type(e).__name__, code)
        if code in (400, 401, 403, 404, 429):
            raise RuntimeError("request stopped") from None
        return False
    i.store(path, data, True)
    record.update(digest=i.sha(data), size=len(data))
    try:
        i.need(len(data) <= LIMIT)
        n = len(validate(data, job))
    except Exception as ex:
        log(dict(**record, phase="invalid", category=type(ex).__name__))
        raise RuntimeError("unexpected response schema") from None
    log(dict(**record, phase="ok", rows=n))
    return True


def run(args):
    _, jobs = schedule()
    spec = i.pack(inventory(jobs))
    destination = folder()
    lock = destination / "query.lock"
    if args == ["--plan"]:
        i.need(destination.resolve() == destination)
        destination.mkdir()
        i.store(lock, spec, True)
        print("acquisition", i.sha(spec))
        return
    i.need(len(args) == 2 and args[0] in ("--probe", "--complete") and i.read(lock, args[1]) == spec)
    history = destination / "activity.jsonl"
    events = [json.loads(x) for x in i.read(history).splitlines()] if history.exists() else []
    if args[0] == "--probe":
        jobs = [jobs[0], jobs[200]]
    finished = 0
    for job in jobs:
        key = job["name"]
        old = [r for r in events if r["key"] == key]
        ok = [r for r in old if r["phase"] == "ok"]
        starts = [r for r in old if r["phase"] == "begin"]
        i.need(len(starts) * 2 == len(old) and len(ok) <= 1, "previous attempt unresolved")
        if ok:
            verify(job, ok[0])
            finished += 1
            continue
        for count in range(len(starts) + 1, TRIALS + 1):
            time.sleep(FREQUENCY if count == 1 else 5 * count)
            if attempt(job, count):
                finished += 1
                break
        else:
            print("unavailable", key)
        if finished % 20 == 0 or args[0] == "--probe":
            print("complete", finished, key)
    print("available", finished, "of", len(jobs))


def verify(job, record):
    i.need(record["key"] == job["name"] and record["url"] == i.sha(job["url"].encode()))
    num = record["attempt"]
    i.need(type(num) is int and 1 <= num <= TRIALS)
    path = folder() / (job["name"] + f"-{num}.json")
    data = i.read(path, record["digest"])
    i.need(len(data) == record["size"] <= LIMIT)
    rows = validate(data, job)
    i.need(len(rows) == record["rows"])
    return rows


if __name__ == "__main__":
    run(sys.argv[1:])
