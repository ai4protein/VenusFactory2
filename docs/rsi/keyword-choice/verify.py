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


PINS = {
    "capacity.json": "63929df83cdaeca2c95511fa8986da3b9c95c96c7f10e3c658b5a27cddf08e21",
    "eligibility_requests.json": "700aed9c12d443f0a76cd979bcbdc531ac3374089db79db63491ded44ada37b0",
    "earlier_commitments.json": "8ac4bcba4f22b6ae691c97d8ee4b47dfd4ae37aee0eb45db12c8ffbac8b82f65",
    "inventory.json": "973ddad0fe6d1896a4544b51a23bc82526f4bc2fdeadbfa1ac1c736c7240494a",
    "count_log.json": "92c1691a4a77203fd0b7a025e7a7e5d5305f759368cf183947b183442a4dc590",
    "frame_counts.json": "230cf0b597e90f18ecdea72fa451d556aba47171312085b4cf88ec1ec8c5748f",
}


def read(path):
    location = HERE / path
    need(location.is_file() and not location.is_symlink(), "source path")
    raw = location.read_bytes()
    need(digest(raw) == PINS[path], "source fingerprint")
    return json.loads(raw)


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

def validate_counts(report):
    def visit(obj):
        for k, value in obj.items():
            if type(value) is dict:
                visit(value)
            elif k == "eligible":
                need(type(value) is bool, "decision type")
            elif k in {"plan", "earlier", "receipts", "allocation"}:
                need(checks.signature(value), "hash format")
            else:
                need(type(value) is int and value >= 0, "nonnegative integer")

    visit(report)
    need(set(report) == set("allocation author_keys_across_journals checked coverage domains earlier "
                            "eligible independent multiple_topics plan receipts".split()), "summary fields")
    topics = set(t for t, _ in f.TERMS)
    need(set(report["domains"]) == set(report["coverage"]["stages"]) == topics, "topics")
    need(report["author_keys_across_journals"] <= report["coverage"]["shared_before_ownership"],
         "shared author keys")
    for item in report["domains"].values():
        sample = item["sample"]
        need(item["no_doi"] <= item["available"] and item["journals"] <= item["available"],
             "available papers")
        need(sample["fit_journals"] <= min(item["journals"], sample["fitted"]) and
             sample["group_available"] >= 30 * sample["groups"] + sample["partial"] and
             sample["discarded"] >= sample["fit_available"] - sample["fitted"] and
             sample["groups"] <= item["journals"] - sample["fit_journals"], "journal limits")
    x = report["checked"]
    need(x["doi"] <= x["record"] and 0 < x["venue"] <= min(x["author"], x["record"]),
         "identity counts")


def capacity(inv, doc, report):
    validate_counts(report)
    need(digest(wire(report)) == PINS["capacity.json"] and
         digest(wire(doc)) == PINS["eligibility_requests.json"] and
         digest(wire(inv)) == PINS["inventory.json"], "published snapshot")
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
