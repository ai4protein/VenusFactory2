"""Fail closed on receipt drift or observed overlap. No access to decision vectors."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta
import json
import re

import blind_collect as source
import commitments
from frame_counts import HERE, TERMS, YEARS, digest, need, wire


def signature(value):
    return isinstance(value, str) and bool(re.fullmatch(r"[0-9a-f]{64}", value))


def bind(history):
    path = commitments.PUBLIC
    need(path.is_file() and not path.is_symlink(), "missing historical commitments")
    raw = path.read_bytes()
    need(wire(commitments.snapshot(history)) == raw, "historical inventory drift")
    return digest(raw)


def batch_sizes(inventory):
    for topic, _ in TERMS:
        count = 0
        for year in YEARS:
            n = inventory["flow"][f"{topic}-{year}"]["counts"]["candidate"]
            count += n
            for start in range(0, n, source.LIMIT):
                yield topic, year, min(n - start, source.LIMIT)
        need(count == inventory["candidates"][topic], "candidate totals")


def check_log(rows, sizes, tokens=None):
    index = 0
    seen = set()
    previous = None
    base = set("attempt plan query size status topic utc year".split())
    for batch, (topic, year, size) in enumerate(sizes):
        need(index < len(rows), "missing receipt")
        token = rows[index]["query"]
        need(signature(token) and token not in seen, "repeated query")
        if tokens is not None:
            need(token == tokens[batch], "query content")
        seen.add(token)
        for attempt in range(1, 5):
            need(index < len(rows), "no success")
            r = rows[index]
            index += 1
            moment = datetime.fromisoformat(r["utc"])
            need(moment.utcoffset() == timedelta(0), "timestamp")
            need(previous is None or moment - previous >= timedelta(seconds=0.8), "request interval")
            previous = moment
            need((r["topic"], r["year"], r["size"], r["attempt"], r["query"], r["plan"]) ==
                 (topic, year, size, attempt, token, source.MASK), "request identity")
            need(all(type(r[k]) is int for k in ("size", "year", "attempt")), "integer fields")
            if "failure" in r:
                need(set(r) == base | {"failure"} and
                     re.fullmatch(r"[A-Za-z]+", r["failure"]), "unresolved response")
                status = r["status"]
                need(status is None or type(status) is int and
                     (status == 400 or 500 <= status < 600), "non-retryable status")
            else:
                need(set(r) == base | {"bytes", "projection", "response", "seal"} and
                     r["status"] == 200 and type(r["bytes"]) is int and
                     0 < r["bytes"] <= 33554432, "successful response")
                need(all(signature(r[k]) for k in ("projection", "response", "seal")), "bad hash")
                break
        else:
            raise ValueError("unresolved batch")
    need(index == len(rows) and (tokens is None or len(seen) == len(tokens)), "unexpected receipts")


def validate_public(doc, inventory, tokens=None):
    need(doc["mask"] == source.MASK and doc["protocol"] == source.pm.PLAN and
         doc["origin"] == digest(wire(inventory)), "source plans")
    sizes = list(batch_sizes(inventory))
    rows = doc["attempts"]
    check_log(rows, sizes, tokens)
    need(doc["articles"] == sum(r[2] for r in sizes) and doc["batches"] == len(sizes) and
         doc["checksum"] == digest(b"".join(map(wire, rows))), "log reconciliation")


def validate_local():
    tokens = [digest(source.address(ids).encode()) for _, _, ids in source.groups()]
    validate_public(json.loads(source.PUBLIC.read_bytes()),
                    json.loads((HERE / "inventory.json").read_bytes()), tokens)

def disjoint(rows, partitions, stats):
    authors, journals, units, copies = {}, {}, set(), set()
    need(set(partitions) == set(stats["domains"]) == {k for k, _ in TERMS}, "topic coverage")
    for topic, p in partitions.items():
        s = stats["domains"][topic]["sample"]
        need(len(p["fit"]) == s["fitted"] <= 1000 and
             len(p["development"]) == min(s["groups"], 40) and
             len(p["assessment"]) == min(max(s["groups"] - 40, 0), 60), "partition dimensions")
        need(s["eligible"] == (s["fitted"] == 1000 and s["groups"] >= 100), "eligibility")
        fitted = Counter()
        for index, block in enumerate([p["fit"], *p["development"], *p["assessment"]]):
            need(index == 0 or len(block) == 30, "incomplete block")
            for i in block:
                t, _, record = rows[i]
                need(t == topic and i == record["number"] and i not in units, "paper ownership")
                units.add(i)
                j = record["journal"]
                tag = topic, index
                need(j and journals.setdefault(j, tag) == tag, "shared journal")
                if not index:
                    fitted[j] += 1
                need(record["authors"], "missing authors")
                for a in record["authors"]:
                    need(authors.setdefault(a, j) == j, "shared author across journals")
                for name, values in (("title", [record["title"]]), ("abstract", [record["abstract"]]),
                                     ("doi", record["dois"])):
                    for value in values:
                        need(value and (name, value) not in copies, "repeated identity")
                        copies.add((name, value))
        need(max(fitted.values(), default=0) <= 250 and len(fitted) == s["fit_journals"], "training cap")
    need(stats["eligible"] == all(v["sample"]["eligible"] for v in stats["domains"].values()),
         "all domains required")
    return dict(unique_records=len(units), unique_journals=len(journals), observed_author_keys=len(authors))


def flow(rows, hist, stats):
    """Rebuild journal counts and shared author counts at each exclusion boundary."""
    import grouping as g
    duplicates = g.collisions(rows)
    available = defaultdict(Counter)
    totals = Counter()
    counts = {t: {} for t in g.DOMAINS}
    aliases = defaultdict(set)
    kept = []
    for i, (topic, _, r) in rows.items():
        if g.exclude(r, hist, duplicates) is None:
            kept.append(i)
            available[r["journal"]][topic] += 1
            totals[topic] += 1
            for a in r["authors"]:
                aliases[a].add(r["journal"])
    assigned = {j: g.owner(v, totals) for j, v in available.items()}
    placed = [i for i in kept if assigned[rows[i][2]["journal"]] == rows[i][0]]
    survivors, _ = g.separate(rows, hist)
    chosen = [i for venues in survivors.values() for items in venues.values() for i in items]
    for topic, detail in counts.items():
        d = stats["domains"][topic]
        for name, subset in (("submitted", rows), ("screened", kept),
                             ("journal_owner", placed), ("author_screen", chosen)):
            values = [rows[i][2]["journal"] for i in subset if rows[i][0] == topic]
            detail[name] = dict(papers=len(values), journals=len(set(values) - {None, ""}))
        need(detail["submitted"]["papers"] == d["initial"] and
             detail["screened"]["papers"] == d["before_assignment"] and
             detail["journal_owner"]["papers"] == d["available"] + d["removed"].get("another_journal", 0) and
             detail["author_screen"] == dict(papers=d["available"], journals=d["journals"]), "journal flow")
    return dict(stages=counts, shared_before_ownership=sum(len(v) > 1 for v in aliases.values()))
