"""Reconcile the complete article titles and record every request outcome."""
from collections import Counter, defaultdict
import html
import json
import re
import unicodedata

import expanded_inputs as a
import index_inputs as i
import public_links as links

QUERY = "e66887f44c6edcda73d59dbea3b1d55620e7d2f0c5823e703b79c20038995d28"


def normal(title):
    value = unicodedata.normalize("NFKC", html.unescape(title)).casefold()
    return tuple(re.findall(r"[^\W_]+", value))


def request_records(events, jobs, attempts):
    """Pair every start with its outcome. Never prefer one of two successful replies."""
    lookup = {j["name"]: i.sha(j["url"].encode()) for j in jobs}
    numbers = Counter()
    answers = {}
    active = None
    kinds = Counter()
    for row in events:
        key = row["key"]
        i.need(row["url"] == lookup.get(key) and key in lookup and key not in answers, "lookup ledger")
        code = row["phase"]
        if code == "begin":
            i.need(active is None and numbers[key] < attempts)
            numbers[key] += 1
            active = key
        else:
            i.need(code in ("ok", "invalid", "failed") and key == active, "orphan event")
            kinds[code] += 1
            active = None
            if code == "ok":
                answers[key] = row
        i.need(row["attempt"] == numbers[key])
    i.need(active is None and all(k in answers or numbers[k] == attempts for k in lookup),
           "unfinished lookup")
    return answers, dict(kinds)


def candidate(row, refs):
    """Reject short or ambiguous titles. Both source and index variants enter exclusions."""
    title = normal(row["title"])
    if row["group"] == "Genia":
        same = [r for r in refs if title == normal(r.get("title", ""))]
    else:
        i.need(row["group"] == "ProGene")
        same = [r for r in refs if r["id"] == row["number"]]
    if not same:
        return "short" if len(title) < 6 else "not_indexed", []
    if len(same) != 1:
        return "ambiguous", same
    ref = same[0]
    if ref.get("pmid") != ref["id"] or ref.get("source") != "MED":
        return "conflicting_number", same
    text = normal(ref.get("title", ""))
    if len(title) < 6 or len(text) < 6:
        return "short", same
    if title != text:
        return "title", same
    if row["group"] == "ProGene" and normal(row["beginning"])[:len(text)] != text:
        return "title", same
    return "linked", same


def project(ref):
    """Keep only bibliographic fields, excluding relevance, citation and subject indexing."""
    return {k: ref.get(k, "") for k in ("source", "id", "pmid", "title", "journalTitle",
                                       "journalIssn", "pmcid", "doi", "authorString", "pubYear")}


def assemble(rows, jobs, events, verify):
    answers, kinds = request_records(events, jobs, links.TRIALS)
    by_part = {(r["group"], r["index"]): r for r in rows}
    table = {}
    by_title = defaultdict(dict)
    by_id = defaultdict(dict)
    for job in jobs:
        key = job["name"]
        refs = verify(job, answers[key]) if key in answers else []
        for r in refs:
            current = project(r)
            group = by_title[normal(r.get("title", ""))]
            i.need(group.get(r["id"], current) == current, "inconsistent metadata")
            group[r["id"]] = current
            by_id[r["id"]][normal(current["title"])] = current
        for index in job["indexes"]:
            name = (job["group"], index)
            i.need(name not in table)
            table[name] = key
    i.need(table.keys() == by_part.keys() and len(by_part) == len(rows))
    saved = []
    for row in rows:
        name = row["group"], row["index"]
        title = normal(row["title"])
        same = by_title[title]
        refs = list(same.values()) if name[0] == "Genia" else list(by_id[row["number"]].values())
        reason, variants = candidate(row, refs)
        if table[name] not in answers:
            reason = "request"
        elif len(same) > 1 or any(len(by_id[x["id"]]) > 1 for x in variants):
            reason = "ambiguous"
        saved.append(dict(row=row, reason=reason, variants=variants))
    return saved, kinds


def extracted():
    rows, jobs = links.schedule()
    i.need(i.read(links.folder() / "query.lock", QUERY) == i.pack(links.inventory(jobs)))
    data = i.read(links.folder() / "activity.jsonl")
    events = [json.loads(v) for v in data.splitlines()]
    items, counts = assemble(rows, jobs, events, links.verify)
    return items, dict(events=i.sha(data), outcomes=counts, links=i.sha(i.pack(items)))


def numbers(items):
    ids = {r["row"]["number"] for r in items if r["row"]["number"]}
    ids.update(i.accession(ref["id"]) for item in items for ref in item["variants"])
    return sorted(ids, key=int)


if __name__ == "__main__":
    documents, outcome = extracted()
    print(outcome)
    for source in ("Genia", "ProGene"):
        print(source, Counter(r["reason"] for r in documents if r["row"]["group"] == source))
    print("distinct publications to check", len(numbers(documents)))
