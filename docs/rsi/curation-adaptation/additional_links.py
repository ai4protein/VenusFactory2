"""A separate title and accession screen for the announced third corpus.

Only the official citation files are opened. Both services receive just the
published MED numbers and no annotations or source text.
"""
from collections import Counter
from datetime import datetime, timezone
import io
import json
import sys
import time
from zipfile import ZipFile

import article_links as link
import expanded_inputs as a
import index_inputs as i
import public_links as ep
import summary_links as pm

ARCHIVE = "679ca89698ca471a7fedc9af95acc8722c127c04eba19660fead406b5b9b52c9"
PROPOSAL = "7ed1be991ff200d92f4ca6c437472f21ff1764947c90bbe5bcb37e3325801e12"
COUNTS = {"training": 3500, "development": 750}
ATTEMPTS = 3
NAME = "DrugProt"


def folder():
    return a.folder() / "additional"


def official():
    return ZipFile(io.BytesIO(i.read(a.folder() / "bioindex.zip", ARCHIVE)))


def path(part, field):
    i.need(part in COUNTS and field in ("abstracs", "entities"))
    return f"drugprot-gs-training-development/{part}/drugprot_{part}_{field}.tsv"


def paragraphs():
    with official() as archive:
        for part, n in COUNTS.items():
            payload = archive.read(path(part, "abstracs")).decode("utf-8").splitlines()
            i.need(len(payload) == n)
            for line in payload:
                number, title, body = line.split("\t")
                i.need(title.strip())
                yield part, i.accession(number), title, body


def sources():
    # 'ProGene' is the existing PMID-plus-title matcher, not the data source.
    # Reuse its query layout and validation. Restore the actual collection name
    # before any eligibility, historical comparison or article assignment.
    docs = [dict(group="ProGene", origin=part, index=k, number=number, title=title, beginning=title)
            for k, (part, number, title, _) in enumerate(paragraphs())]
    i.need(len(set(x["number"] for x in docs)) == len(docs) == sum(COUNTS.values()))
    i.need(Counter(v["origin"] for v in docs) == COUNTS)
    return docs


def timetable():
    i.read(i.HERE / "ADDITIONAL.md", PROPOSAL)
    papers = sources()
    tasks = [dict(j, name=j["name"].replace("ProGene", "index"), service="ep") for j in ep.planned(papers)]
    tasks.extend(dict(j, service="pm") for j in pm.jobs([r["number"] for r in papers]))
    i.need(Counter(x["service"] for x in tasks) == {"ep": 71, "pm": 54})
    i.need(len(set(x["name"] for x in tasks)) == 125)
    lock = i.pack(dict(name=NAME, manifest=PROPOSAL, archive=ARCHIVE, size=COUNTS, order=i.sha(i.pack(tasks)),
                       source=i.sha(i.pack(papers)), attempts=ATTEMPTS, spacing=pm.INTERVAL,
                       files={t: i.sha(i.read(i.HERE / t)) for t in (*pm.FILES, "additional_links.py")}))
    return papers, tasks, lock


def save(row):
    with (folder() / "attempts.jsonl").open("ab") as stream:
        stream.write(i.pack(dict(row, time=datetime.now(timezone.utc).isoformat())))


def data_path(job, trial):
    i.need(type(trial) is int and 1 <= trial <= ATTEMPTS)
    return folder() / (job["name"] + f"-{trial}.json")


def parse(job, raw):
    i.need(job["service"] in ("ep", "pm"))
    if job["service"] == "ep":
        i.need(len(raw) <= ep.LIMIT)
        return ep.validate(raw, job)
    return pm.parse(raw, job)


def request(job, trial):
    dest = data_path(job, trial)
    i.need(not dest.exists())
    row = dict(key=job["name"], attempt=trial, url=i.sha(job["url"].encode()))
    save(dict(row, phase="begin"))
    try:
        raw = ep.get(job["url"]) if job["service"] == "ep" else pm.get(job)
    except Exception as ex:
        code = getattr(ex, "code", None)
        if hasattr(ex, "close"):
            ex.close()
        save(dict(row, phase="failed", category=type(ex).__name__, http=code))
        print("failed", job["name"], trial, type(ex).__name__, code)
        if code in (400, 401, 403, 404, 429):
            raise RuntimeError("service stopped") from None
        return False
    i.store(dest, raw, True)
    row.update(bytes=len(raw), digest=i.sha(raw))
    try:
        value = parse(job, raw)
    except Exception as e:
        save(dict(row, phase="invalid", category=type(e).__name__))
        raise RuntimeError("unexpected response") from None
    save(dict(row, phase="ok", rows=len(value)))
    return True


def check(job, record):
    i.need(record["key"] == job["name"] and record["url"] == i.sha(job["url"].encode()))
    raw = i.read(data_path(job, record["attempt"]), record["digest"])
    result = parse(job, raw)
    i.need(len(raw) == record["bytes"] and len(result) == record["rows"])
    return result


def assemble(key):
    papers, tasks, lock = timetable()
    i.need(i.read(folder() / "query.lock", key) == lock)
    raw = i.read(folder() / "attempts.jsonl")
    logs = [json.loads(v) for v in raw.splitlines()]
    done, kinds = link.request_records(logs, tasks, ATTEMPTS)
    group = [j for j in tasks if j["service"] == "ep"]
    keys = {x["name"] for x in group}
    items, outcomes = link.assemble(papers, group, [v for v in logs if v["key"] in keys], check)
    for item in items:
        item["row"]["group"] = NAME
    paired = {}
    for task in tasks:
        if task["service"] == "pm" and task["name"] in done:
            values = check(task, done[task["name"]])
            i.need(paired.keys().isdisjoint(values))
            paired.update(values)
    return items, paired, dict(ordered=i.sha(raw), outcomes=kinds, ep=outcomes, links=i.sha(i.pack(items)),
                               summaries=i.sha(i.pack(paired)), returned=len(paired))


def run(args):
    _, tasks, lock = timetable()
    plan = folder() / "query.lock"
    if args == ["--plan"]:
        i.need(folder().resolve() == folder())
        folder().mkdir()
        i.store(plan, lock, True)
        print("plan", i.sha(lock))
        return
    i.need(len(args) == 2 and args[0] in ("--probe", "--complete", "--check"))
    i.need(i.read(plan, args[1]) == lock)
    if args[0] == "--check":
        cases, _, report = assemble(args[1])
        print(Counter(r["reason"] for r in cases), report)
        return
    log = folder() / "attempts.jsonl"
    old = [json.loads(k) for k in i.read(log).splitlines()] if log.exists() else []
    if args[0] == "--probe":
        tasks = [tasks[0], tasks[71]]
    success = 0
    for job in tasks:
        trials = [r for r in old if r["key"] == job["name"]]
        answers = [k for k in trials if k["phase"] == "ok"]
        n = sum(k["phase"] == "begin" for k in trials)
        i.need(n * 2 == len(trials) and len(answers) <= 1)
        if answers:
            check(job, answers[0])
            success += 1
            continue
        for count in range(n + 1, ATTEMPTS + 1):
            time.sleep(pm.INTERVAL if count == 1 else count * 6)
            if request(job, count):
                success += 1
                break
        if success % 10 == 0:
            print("done", success, job["name"])
    print("completed", success, "of", len(tasks))


if __name__ == "__main__":
    run(sys.argv[1:])
