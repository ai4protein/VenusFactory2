"""Public reconstruction of the sample flow and the pre-request storage interruption."""

from datetime import datetime, timezone
import json
import sys

import scale_blind as b
from transport import digest, need, pack, write

ROOT = b.ROOT
EXCEPTION = ROOT / "collection_pause.json"
REPORT = ROOT / "sample_accounting.json"
RULES = (
    "repeated",
    "earlier_inventory",
    "earlier_citations_or_pilot",
    "previous_linkage",
    "earlier_author",
    "previous_linkage_author",
    "admitted",
)
ORIGINAL = "516665bdd01e3201441ad104262d83ffc28dde053def4b9a4da49e1cee6410b6"


def bounds(total, positive, target):
    """All distributions among an unknown omitted subset of size total-target."""
    need(all(type(k) is int for k in (total, positive, target)))
    need(0 <= positive <= total and 0 < target <= total)
    return [max(0, target + positive - total), min(positive, target)]


def instant(s):
    x = datetime.fromisoformat(s)
    need(x.tzinfo == timezone.utc)
    return x


def check_pause(event, labels, ledger, lock):
    """Confirm the reported break against the exact prefix, not estimated throughput."""
    need(event["lock"] == lock and event["count"] == 100)
    need(
        event["repeated_requests"] == 0
        and event["free_at_resume"] >= event["min"] == 2560 * 1024**2
    )
    need(event["error"] == "ValueError: storage reserve")
    need(len(ledger) == 5 * len(labels))
    entries = [json.loads(line) for line in ledger]
    need([x["part"] for x in entries[4::5]] == list(labels))
    need(
        all(
            type(row["summary"]["records"]) is int and row["summary"]["records"] == 30000
            for row in entries[4::5]
        )
    )
    requested = set()
    for i, k in enumerate(labels):
        a, c, d, e, last = entries[5 * i : 5 * i + 5]
        need(
            [z["event"] for z in [a, c, d, e, last]]
            == ["start", "received", "start", "received", "recorded"]
        )
        body = f"pubmed26n{k:04}.xml.gz"
        need(a["item"] == c["item"] == body + ".md5" and d["item"] == e["item"] == body)
        need(requested.isdisjoint((a["item"], d["item"])))
        requested.update([a["item"], d["item"]])
    i = 5 * event["count"]
    need(digest(b"".join(ledger[:i])) == event["ledger"])
    need(
        event["last_part"] == entries[i - 1]["part"]
        and event["next_part"] == entries[i + 4]["part"]
    )
    times = [entries[i - 1]["utc"], event["observed_utc"], event["at_utc"], entries[i]["utc"]]
    need(all(instant(a) < instant(c) for a, c in zip(times, times[1:])))
    return dict(
        from_event=i,
        to_event=i + 1,
        completed=times[0],
        continued=times[-1],
        distinct_requests=len(requested),
        prefix=event["ledger"],
    )


def audit_disjoint(group):
    """Recover the nested experimental roles independently from their sizes."""
    blocks = [("fit", group["fit"])]
    for i, w in enumerate([*group["waves"], group["fifth"]], 1):
        need(
            len(w["learn"]) == 4 and all(len(a) == 4 for a in w["learn"]) and len(w["assess"]) == 80
        )
        blocks.extend([(f"learn_{i}", sum(w["learn"], [])), (f"assess_{i}", w["assess"])])
    need(len(group["fit"]) == 20 and len(group["waves"]) == 4)
    need(len(group["support"]) == 4 and all(len(p) == 6 for p in group["support"]))
    blocks.extend([("support", sum(group["support"], [])), ("target", group["target"])])
    use = [i for _, indices in blocks for i in indices]
    need(len(use) == 820 and use == list(range(820)) and all(type(k) is int for k in use))
    return {name: len(v) for name, v in blocks}


def accounting(source, panels):
    flow = panels["flow"]
    f = flow["frame"]
    records = sum(source["flow"].values())
    need(f["records"] == records == source["records"] == 4950000)
    need(f["projected"] == source["flow"]["projected"] == sum(source["eligible_before_overlap"]))
    n = f["projected"] - f.get("ambiguous_aliases", 0)
    need(n == f["unambiguous"])
    split = {}
    for rule in RULES:
        count = flow["ordered"].get(rule, 0)
        need(type(count) is int and 0 <= count <= n)
        n -= count
        split[rule] = count
    need(not n and not set(flow["ordered"]).difference(RULES))
    admitted = split["admitted"]
    need(admitted == sum(flow["population"]["counts"]))
    a = panels["allocation"]
    c = sum(a["candidates"]) - a["shared"]
    need(c == sum(a["disposition"].values()))
    s = panels["selected"]
    need(s["counts"] == [500, 320] and s["ready"] is True)
    need(a["disposition"]["selected"] == sum(s["counts"]) == sum(s["boundaries"].values()))
    need(s["selected_articles"] == 24 * sum(s["counts"]) <= admitted)
    roles = audit_disjoint(s["groups"])
    n = roles["target"]
    early, late = s["historical_journals"]
    names = sorted(set(early) | set(late))
    contribution = {k: bounds(320, late.get(k, 0), n) for k in names}
    years = {k: bounds(820, s["boundaries"].get(k, 0), n) for k in ("tied", "separated")}
    return dict(
        records=records,
        retained=f["projected"],
        aliases=f.get("ambiguous_aliases", 0),
        ordered=split,
        admitted_not_selected=admitted - s["selected_articles"],
        component_candidates=c,
        disposition=a["disposition"],
        roles=roles,
        signatures=s["signatures"],
        articles=s["selected_articles"],
        prior_early=early,
        prior_late=late,
        prior_target_bounds=contribution,
        boundary_years=s["boundaries"],
        boundary_target_bounds=years,
    )


def calculate():
    source = b.a.source
    pause = b.load(EXCEPTION)
    need(digest(json.dumps(pause, sort_keys=True).encode()) == ORIGINAL)
    proof = check_pause(
        pause, source.GRID, b.plain(source.LEDGER).read_bytes().splitlines(True), source.seal()
    )
    raw = b.a.public()
    flow = accounting(b.load(source.SUMMARY), raw)
    return dict(pause=proof, allocation=digest(pack(raw)), reconciliation=flow, record=ORIGINAL)


if __name__ == "__main__":
    b.prevent_private()
    result = calculate()
    if sys.argv[1:] == ["--write"]:
        write(REPORT, result)
    elif sys.argv[1:] != ["--check"]:
        raise SystemExit("Use --write or --check")
    need(b.plain(REPORT).read_bytes() == pack(result))
    print("verified", digest(pack(result)), result["reconciliation"]["prior_target_bounds"])
