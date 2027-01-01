"""Check public retrieval traces, exclusions and decision to proceed without a service or article files."""
from datetime import datetime
import re
import sys

import deposit_collect as intake
from deposit_service import HERE, STUDY, DELAY, LIMIT, PROBE, RETRY, PROTOCOL, design, document, need, pack, read, sha

SAMPLE = "5e2dfc6f509bb7351a2338a2b270a8a24fb49830905759979b093c4f51b915d3"


def times(trace, urls, previous=None):
    n = 0
    step = 1
    for a, b in trace:
        need(n < len(urls) and 1 <= step <= 3)
        need(a == dict(page=n, attempt=step, url=urls[n], time=a["time"]))
        need(b["start"] == sha(pack(a)) and re.fullmatch("[a-f0-9]{64}", b["content"]))
        start, end = datetime.fromisoformat(a["time"]), datetime.fromisoformat(b["time"])
        need(start <= end and start.utcoffset().total_seconds() == end.utcoffset().total_seconds() == 0)
        if previous:
            last, wait = previous
            need((start-last).total_seconds() >= max(DELAY[step-1], wait), "delay")
        need(type(b["wait"]) is int and b["wait"] >= 0)
        previous = end, b["wait"]
        if b["state"] == "ok":
            need(b["status"] == 200 and 0 < b["bytes"] <= LIMIT)
            n += 1
            step = 1
        else:
            need(b["state"] in {"short", "temporary", "connection"} and b["status"] in (None, 200, *RETRY))
            step += 1
    need(step == 1 and n == len(urls))
    return previous


def collection(data):
    plan = document(intake.PLAN, data["plan"])
    need(read(intake.PLAN) == intake.protocol(plan["probe"]))
    early = document(intake.src.REPORT, plan["probe"])
    need(read(PROTOCOL, early["plan"]) == design())
    for record, pair in zip(early["checks"], PROBE, strict=True):
        need(record["span"] == list(pair) and record["count"] > 0)
    last = times(early["trace"], document(PROTOCOL)["requests"])
    times(data["trace"], plan["addresses"], last)
    periods = data["periods"]
    need(len(periods) == 72)
    for period, info in zip(intake.periods(), periods, strict=True):
        number = info["hits"]
        need(type(number) is int and 0 <= number <= 1_000_000)
        need(info == dict(span=list(period), hits=number, works=min(number, 900), capped=number > 900))
    need(sum(int(r["capped"]) for r in periods) == data["clipped"])
    need(sum(r["works"] for r in periods) == data["returned"] <= 64800)
    collisions = data["returned"]-data["distinct"]
    need(collisions >= 0 and (collisions == data["repeated"] == 0 or
         0 < collisions < data["repeated"] <= 2*collisions))


def sample(report, total):
    flow, result = report["flow"], report["results"]
    counts, flags, origin = (flow[k] for k in ("first", "detected", "sources"))
    need(set(counts) == set(flags) | {"eligible"} and len(flags) == 13)
    need(len(origin) == 19 and {"probes", "med_articles", "preprints", "calendar"} <= origin.keys())
    need(sum(counts.values()) == total == flow["assessed"])
    need(all(0 <= counts[k] <= n <= total for k, n in flags.items()))
    need(all(0 <= v <= total for v in origin.values()))
    need(all(flags[k] == origin[k] for k in ("probes", "med_articles")))
    need(flow["mixed_groups"]*2 <= counts["mixed_member"])
    n = result["groups"]-result["short"]-result["repeated_byline"]
    need(0 <= n <= result["groups"] <= counts["eligible"] and result["articles"] == n*8)
    need(8*(n+result["repeated_byline"])+result["short"] <= counts["eligible"])
    size = result["sizes"]
    need(size == dict(fit=n//3, assessment=n-n//3))
    need(result["minimum"] == dict(fit=32, assessment=64))
    failed = [k for k in ("fit", "assessment") if size[k] < result["minimum"][k]]
    need(result["missing"] == failed and result["sufficient"] is (not failed))
    m, limit = result["distinct_members"], result["largest"]
    need(0 <= m <= size["assessment"] <= m*limit and 0 <= limit <= size["assessment"])
    need(0 <= result["members_in_fit"] <= min(m, size["fit"]))
    a, b, c = (result[s] for s in ("med_overlap", "fit_overlap", "neither"))
    need(0 <= c <= size["assessment"] and max(a, b) <= size["assessment"]-c <= a+b)
    return size["fit"], size["assessment"], not failed


def audit():
    report = document(HERE/"sample.json", SAMPLE)
    lock = document(HERE/"allocation_readers.lock", report["protocol"])
    original = document(HERE/"allocation.lock", lock["original"])
    need(all(lock[k] == original[k] for k in ("collected", "previous", "previous_code")))
    need({k for k, v in original["local"].items() if lock["local"][k] != v} == {"deposit_sample.py"})
    for root, key in ((HERE, "local"), (STUDY, "previous_code")):
        for name, pin in lock[key].items():
            need(re.fullmatch(r"[a-z_]+\.py", name) or name == "READERS.md")
            read(root/name, pin)
    earlier = document(STUDY/"inventory.json", lock["previous"])
    need(earlier["sample"]["journals"] == 402 and earlier["flow"]["studied"] == 77209)
    data = document(intake.REPORT, lock["collected"])
    collection(data)
    n, m, adequate = sample(report, data["returned"])
    return data["returned"], data["clipped"], n, m, adequate


if __name__ == "__main__":
    need(len(sys.argv) == 1)
    print("Crossref records, capped windows, fit and assessment journals, sufficient", audit())
