"""Replay the published aggregate checks without any network or article data."""
from datetime import date, datetime
import json
from collections import Counter

import blind_collect as b
import check_field
import frame_counts as f
from frame_counts import HERE, need, digest, wire
import frame_ids as ids
import screen_checks as checks


def read(path):
    return json.loads((HERE / path).read_bytes())


def log(events, expected):
    need(digest(b"".join(map(wire, events))) == expected, "ledger digest")
    stamps = [datetime.fromisoformat(e["utc"]) for e in events]
    need(all((b - a).total_seconds() >= .8 for a, b in zip(stamps, stamps[1:])), "interval")


def frame():
    for name, pin in (("COUNT", f.PLAN), ("IDENTIFIERS", ids.PLAN),
                      ("ASSIGNMENT", b.pm.PLAN), ("MASKING", b.MASK)):
        need(digest((HERE / (name + ".md")).read_bytes()) == pin, "plan")
    data = read("frame_counts.json")
    events = read("count_log.json")
    need(data["plan"] == f.PLAN and data["attempts"] == len(events) == 15, "count attempts")
    log(events, data["ledger"])
    indexed = dict(f.TERMS)
    for i, (e, (key, y, q, url)) in enumerate(zip(events, f.requests(), strict=True)):
        years = f.YEARS if y == "union" else (y,)
        need((key, y, q, digest(url.encode()), f.PLAN) ==
             (e["topic"], e["year"], e["query"], e["url_digest"], e["plan"]), "count request")
        need(e["translation"] == check_field.literal((key, indexed[key]), years), "literal field")
        need(e["status"] == 200 and not any(e["flags"].values()) and e["attempt"] == 1 and
             e.get("failure") == ("ValueError" if i == 0 else None) and
             checks.signature(e["body"]) and e["total"] == data["topics"][key][str(y)], "count")
    need(data["minimum"] == 4000 and data["large_enough"] and
         min(v["union"] for v in data["topics"].values()) >= 4000, "initial floor")
    inv = read("inventory.json")
    src = inv["source"]
    need(src["plan"] == ids.PLAN and src["counts"] == digest(f.OUT.read_bytes()), "ID frame")
    log(src["events"], src["ledger"])
    candidates = Counter()
    single = 0
    cells = [(t, y) for t in f.TERMS for y in f.YEARS]
    for (topic, y), e in zip(cells, src["events"], strict=True):
        url = ids.url(topic, y, date(y, 1, 1), date(y, 12, 31))
        n = data["topics"][topic[0]][str(y)]
        flow = inv["flow"][f"{topic[0]}-{y}"]
        counts = flow["counts"]
        need(e["request"] == digest(url.encode()) and e["plan"] == ids.PLAN and
             e["count"] == e["returned"] == n <= ids.LIMIT and e["attempt"] == 1 and e["status"] == 200
             and checks.signature(e["response"]) and checks.signature(e["saved"]), "identifier request")
        need(n == flow["total"] == sum(counts.values()) and checks.signature(flow["hash"]) and
             set(counts) <= {"candidate", "prior", "probe", "multiple"} and min(counts.values()) >= 0,
             "screen flow")
        candidates[topic[0]] += counts["candidate"]
        single += n - counts.get("multiple", 0)
    need(single + inv["duplicates"] == inv["distinct"] and candidates == inv["candidates"] and
         min(candidates.values()) >= 4000 and inv["permitted"], "distinct identifiers")
    prev = read("earlier_commitments.json")
    old = inv["history"]
    need(prev["projection"] == digest((HERE / "inventory.json").read_bytes()), "previous inventory")
    need([s["n"] for s in prev["numbers"]] == old["sources"] + [old["incoming"]], "earlier IDs")
    for field in ("titles", "dois", "probes"):
        need(prev[field]["n"] == old[field], "earlier aliases")
    need(all(checks.signature(i["commitment"]) for i in
             [*prev["numbers"], prev["titles"], prev["dois"], prev["probes"]]), "fingerprint")
    return inv

def capacity(inv, doc, report):
    checks.validate_public(doc, inv)
    need(report["plan"] == b.MASK and report["earlier"] == digest((HERE / "earlier_commitments.json").read_bytes()) and
         report["receipts"] == digest((HERE / "eligibility_requests.json").read_bytes()) and
         checks.signature(report["allocation"]), "commitments")
    checks2 = report["checked"]
    n = 0
    for topic, initial in inv["candidates"].items():
        item = report["domains"][topic]
        removed = item["removed"]
        need(initial == item["initial"] == sum(removed.values()) + item["available"], "initial flow")
        need(item["before_assignment"] == item["available"] + removed.get("another_topic", 0) +
             removed.get("another_journal", 0), "allocation flow")
        stages = report["coverage"]["stages"][topic]
        order = ("submitted", "screened", "journal_owner", "author_screen")
        values = [stages[k]["journals"] for k in order]
        need(values == sorted(values, reverse=True) and item["journals"] == values[-1], "journal counts")
        need([stages[k]["papers"] for k in order] == [initial, item["before_assignment"],
             item["available"] + removed.get("another_journal", 0), item["available"]], "paper counts")
        s = item["sample"]
        need(s["fit_available"] + s["group_available"] == item["available"] ==
             s["fitted"] + 30 * s["groups"] + s["discarded"] + s["partial"], "retention")
        need(0 <= s["partial"] < 30 and 0 <= s["fitted"] <= min(1000, s["fit_available"],
             250 * s["fit_journals"]) and s["unused_complete"] == max(0, s["groups"] - 100)
             and s["eligible"] == (s["fitted"] == 1000 and s["groups"] >= 100), "capacity")
        n += s["fitted"] + 30 * min(100, s["groups"])
    other = report["independent"]
    need(n == checks2["record"] == other["unique_records"] == checks2["title"] == checks2["abstract"]
         and checks2["author"] == other["observed_author_keys"] and
         checks2["venue"] == other["unique_journals"], "identity checks")
    need(report["eligible"] == all(x["sample"]["eligible"] for x in report["domains"].values()), "decision")


if __name__ == "__main__":
    inventory = frame()
    doc = read("eligibility_requests.json")
    report = read("capacity.json")
    capacity(inventory, doc, report)
    print("Reconciled", doc["batches"], "batches and", doc["articles"], "records")
    print("Number of journal groups", {k:v["sample"]["groups"] for k,v in report["domains"].items()})
    print("Passes the sample size check", report["eligible"])
