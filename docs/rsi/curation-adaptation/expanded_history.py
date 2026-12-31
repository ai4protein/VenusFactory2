"""Historical match checks for the expanded intake. No program or score input."""
from collections import Counter, defaultdict
import json
import re
import sys

import article_links as first
import index_inputs as i
import screen_index as previous
import summary_links as second

PARTS = ("Genia", "ProGene")
PRIMARY = ("request", "short", "not_indexed", "ambiguous", "conflicting_number", "title",
           "no_second", "second_title", "second_identifier", "journal", "year")
ORDER = (*PRIMARY, "duplicate", "previous_intake", *previous.ORDER[1:])
PROTOCOL = ("LINKAGE.md", "CAPACITY.md", "identities.json", "identities.lock", "screen_index.py",
            "expanded_history.py", "test_expanded_history.py", "test_article_links.py", *second.FILES)
FIRST = "5c8abf8d31c22a22cd4accae88f2616691db4f572f9cf19665207cd4ea7fc7d7"
LOCK = i.HERE / "expanded.lock"
REPORT = i.HERE / "expanded.json"


def plan(key):
    i.read(i.HERE / "identities.json", FIRST)
    i.read(second.folder() / "query.lock", key)
    return i.pack(dict(check=key, public=first.QUERY, files={p: i.sha(i.read(i.HERE / p)) for p in PROTOCOL},
                       order=ORDER, old=previous.PINS))


def aliases(ref, summary, reader):
    prefixes = defaultdict(set)
    for r in summary.get("articleids") or ():
        v = r.get("value", "")
        if v:
            prefixes[r["idtype"]].add(v)
    med = {ref["id"]}
    med.update(prefixes["pubmed"])
    if ref.get("pmid"):
        med.add(i.accession(ref["pmid"]))
    pmc = {v.upper() for v in prefixes["pmc"] if re.fullmatch(r"PMC[0-9]+", v.upper())}
    if ref.get("pmcid"):
        pmc.add(ref["pmcid"].upper())
    dois = {reader.doi(k) for k in (*prefixes["doi"], ref.get("doi") or "") if k}
    conflict = len(med) != 1 or len(pmc) > 1 or len(dois) > 1
    if summary and summary["uid"] != ref["id"]:
        conflict = True
    symbols = reader.tags(ref.get("title") or "", dois, med, pmc)
    if summary.get("title"):
        symbols.update(reader.tags(summary["title"], [], []))
    return symbols, {i.accession(k) for k in med}, conflict


def bibliographic(ref, second_row, reader):
    symbols, ids, conflict = aliases(ref, second_row, reader)
    serials = sorted({v for raw in (ref.get("journalIssn"), second_row.get("issn"), second_row.get("essn"))
                      for v in reader.serials(raw or "")})
    people = sorted({reader.key("author/" + " ".join(first.normal(x["name"])))
                     for x in second_row.get("authors") or []
                     if x.get("name") and x.get("authtype") == "Author" and len(first.normal(x["name"])) >= 2})
    name = first.normal(ref.get("journalTitle") or "")
    venue = ["s" + reader.key(q) for q in serials]
    if name:
        venue.append("j" + reader.key(" ".join(name)))
    year = str(ref.get("pubYear") or "")
    if not second_row:
        why = "no_second"
    elif first.normal(second_row.get("title") or "") != first.normal(ref.get("title") or ""):
        why = "second_title"
    elif conflict:
        why = "second_identifier"
    elif not name or not serials:
        why = "journal"
    elif not re.fullmatch(r"(?:19|20)[0-9]{2}", year):
        why = "year"
    else:
        why = ""
    return symbols, ids, dict(check=why, venues=venue, people=people, year=year)


def collect(documents, summaries, reader):
    out = []
    for item in documents:
        row = item["row"]
        ids = {row["number"]} if row["number"] else set()
        terms = reader.tags(row["title"], [], ids)
        details = {}
        for ref in item["variants"]:
            symbols, med, value = bibliographic(ref, summaries.get(ref["id"], {}), reader)
            terms.update(symbols)
            ids.update(med)
            details = value
        i.need(terms and all(re.fullmatch(r"[tardp][0-9a-f]{64}", term) for term in terms))
        if item["reason"] == "linked":
            i.need(len(item["variants"]) == 1)
            failure = details["check"]
        else:
            failure = item["reason"]
        i.need(failure in PRIMARY or not failure)
        if not failure:
            i.need(len(ids) == 1 and details["year"] and details["venues"])
        out.append(dict(group=row["group"], index=row["index"], origin=row["origin"],
                        failure=failure, numbers=sorted(ids), keys=sorted(terms),
                        venues=details.get("venues", []), people=details.get("people", []),
                        year=details.get("year", "")))
    return out


def history(rows, source, reader):
    # The original matcher takes a set of keys and a set of numbers. Supply
    # the union, even for unresolved titles without a usable PMID.
    all_keys = sorted({k for r in rows for k in r["keys"]})
    all_ids = sorted({v for r in rows for v in r["numbers"]})
    i.need(all_ids and all_keys)
    probes = [dict(number=n, keys=[]) for n in all_ids]
    probes[0]["keys"] = all_keys
    return previous.observed(source, reader, probes)


def screen(rows, past, old):
    i.need(set(past) == set(previous.ORDER[1:]))
    seen = set()
    count = Counter()
    entries = Counter()
    for row in rows:
        k = row["group"], row["index"]
        i.need(k not in seen and k[0] in PARTS)
        seen.add(k)
        i.need(row["keys"] and len(set(row["keys"])) == len(row["keys"]))
        count.update(row["keys"])
        if k[0] == "Genia":
            entries[row["origin"]] += 1
    duplicate = {v for v, n in count.items() if n > 1}
    matched = dict(duplicate=duplicate, previous_intake=old, **past)
    result = []
    for row in rows:
        found = {reason for reason, keys in matched.items() if not keys.isdisjoint(row["keys"])}
        if row["group"] == "Genia" and entries[row["origin"]] > 1:
            found.add("duplicate")
        if row["failure"]:
            i.need(row["failure"] in PRIMARY)
            found.add(row["failure"])
        reasons = [r for r in ORDER if r in found]
        result.append(dict(row, reasons=reasons, reason=reasons[0] if reasons else "retained"))
    return result


def flow(rows):
    kept = [r for r in rows if r["reason"] == "retained"]
    keys = [v for r in kept for v in r["keys"]]
    i.need(len(keys) == len(set(keys)))
    stats = {}
    for name in (*PARTS, "pooled"):
        part = [r for r in rows if r["group"] == name or name == "pooled"]
        first_counts = {k: sum(r["reason"] == k for r in part) for k in (*ORDER, "retained")}
        any_counts = {k: sum(k in r["reasons"] for r in part) for k in ORDER}
        ok = [r for r in part if r["reason"] == "retained"]
        i.need(sum(first_counts.values()) == len(part))
        i.need(all(first_counts[k] <= any_counts[k] for k in ORDER))
        stats[name] = dict(n=len(part), first=first_counts, hits=any_counts,
                           multiple=sum(len(r["reasons"]) >= 2 for r in part),
                           journal_titles=len({v for r in ok for v in r["venues"] if v.startswith("j")}),
                           with_authors=sum(bool(r["people"]) for r in ok),
                           decades=dict(Counter(r["year"][:3] + "0" for r in ok)))
    return stats


def run(args):
    if len(args) == 2 and args[0] == "--plan":
        i.need(not REPORT.exists() and not (i.home() / "expanded_roster.json").exists())
        raw = plan(args[1])
        i.store(LOCK, raw, True)
        print("identity plan", i.sha(raw))
        return
    i.need(len(args) == 2 and args[0] in ("--screen", "--verify"))
    write = args[0] == "--screen"
    key = json.loads(i.read(LOCK, args[1]))["check"]
    i.need(plan(key) == i.read(LOCK))
    roster = i.home() / "expanded_roster.json"
    if write:
        i.need(not roster.exists() and not REPORT.exists())
    stage, reader = previous.setup()
    records, pairs, attempts = second.load(key)
    before = {k for r in i.index(reader.tags) for k in r["keys"]}
    rows = collect(records, pairs, reader)
    i.need(Counter(r["group"] for r in rows) == {"Genia": 2000, "ProGene": 3308})
    cache, info = history(rows, stage, reader)
    result = screen(rows, cache, before)
    stats = flow(result)
    digest = i.sha(i.pack(result))
    detail = dict(counts=stats, roster=digest, inventory=info, plan=args[1],
                  bibliographic=json.loads(i.read(second.folder() / "query.lock", key))["origin"],
                  second=attempts)
    i.store(roster, i.pack(result), write)
    i.store(REPORT, i.pack(detail), write)
    for name, report in stats.items():
        print(name, {k: n for k, n in report["first"].items() if n}, "multiple", report["multiple"],
              "journal titles", report["journal_titles"], "authors", report["with_authors"])
    print(args[0], len(rows), "roster", digest, "summary", i.sha(i.read(REPORT)))


if __name__ == "__main__":
    run(sys.argv[1:])
