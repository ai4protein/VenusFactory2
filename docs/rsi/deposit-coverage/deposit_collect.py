"""One bounded relevance page per calendar interval. No link or author statistics."""
import calendar
from collections import Counter
import sys

import deposit_service as src
from deposit_service import HERE, document, home, need, pack, put, read, sha

PLAN = HERE / "intake.lock"
REPORT = HERE / "intake.json"
SIZE = 900


def periods():
    intervals = []
    for month in range(1, 13):
        high = calendar.monthrange(2026, month)[1]
        for left in (1, 6, 11, 16, 21, 26):
            right = left+4 if left != 26 else high
            intervals.append((f"2026-{month:02}-{left:02}", f"2026-{month:02}-{right:02}"))
    return intervals


def protocol(probe):
    initial = document(src.REPORT, probe)
    need(read(src.PROTOCOL, initial["plan"]) == src.design())
    code = ("TRANSFER.md", "SAMPLE_PLAN.md", "deposit_collect.py", "test_deposit_collect.py")
    urls = [sha(src.address(day, SIZE).encode()) for day in periods()]
    need(len(set(urls)) == len(urls) == 72)
    return pack(dict(probe=probe, source={k: sha(read(HERE/k)) for k in code},
                     size=SIZE, addresses=urls))


def stream(online, trace):
    folder = home() / "batches"
    for i, span in enumerate(periods()):
        raw = src.one(folder, i, span, SIZE, online, trace)
        available, rows = src.unpack(raw, SIZE)
        yield span, available, rows
    src.finished(folder, trace)


def summaries(span, available, rows):
    return dict(span=list(span), hits=available, works=len(rows), capped=available > len(rows))


def verify_data(rows, key):
    plan = document(PLAN, key)
    need(read(PLAN) == protocol(plan["probe"]))
    need(rows["plan"] == key and len(rows["periods"]) == 72)
    return plan


def replay(report):
    verify_data(report, report["plan"])
    trace = []
    for i, (span, total, items) in enumerate(stream(False, trace)):
        need(summaries(span, total, items) == report["periods"][i])
        for article in items:
            yield span, article
    need(trace == report["trace"])


def obtain(key, online):
    plan = document(PLAN, key)
    need(read(PLAN) == protocol(plan["probe"]))
    capacity = document(src.REPORT, plan["probe"])
    src.collect(capacity["plan"], False)
    folder = home() / "batches"
    if online:
        need(not REPORT.exists() and capacity["trace"][-1][1]["wait"] == 0)
        folder.mkdir(mode=0o700, exist_ok=True)
    trace, blocks, seen = [], [], Counter()
    for i, (span, hits, rows) in enumerate(stream(online, trace)):
        seen.update(x["DOI"].strip().casefold() for x in rows)
        blocks.append(summaries(span, hits, rows))
        print("page", i+1, "returned", len(rows), "available", hits, "attempts", len(trace), flush=True)
    need(len(blocks) == 72 and seen.total() == sum(v["works"] for v in blocks))
    result = dict(plan=key, trace=trace, periods=blocks, returned=seen.total(), distinct=len(seen),
                  repeated=sum(n for n in seen.values() if n > 1), clipped=sum(t["capped"] for t in blocks))
    print("article counts", result["returned"], len(seen), "truncated windows", result["clipped"])
    print("intake", put(REPORT, pack(result), online), flush=True)


def run(args):
    need(len(args) == 2 and args[0] in ("--plan", "--gather", "--check"))
    if args[0] == "--plan":
        need(not REPORT.exists() and not (home()/"batches").exists())
        print("plan", put(PLAN, protocol(args[1])))
    else:
        obtain(args[1], args[0] == "--gather")


if __name__ == "__main__":
    run(sys.argv[1:])
