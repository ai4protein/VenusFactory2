"""Account for every sampled reference without fitting or using any outcome."""
import argparse
from collections import Counter
import json
import scope_sample as s


def classify(row, counts, prior):
    _, titles, dois, banned, _ = prior
    if row.get("missing") or row.get("book"):
        return "unavailable"
    if not row["english"] or not row["indexed"]:
        return "language_or_indexing"
    if not row["protein"]:
        return "other_subject"
    if not row["title"]:
        return "no_title"
    if bytes.fromhex(row["title"]) in titles:
        return "earlier_title"
    if counts[0][row["title"]] > 1:
        return "shared_title"
    if dois.intersection(row["doi"]):
        return "earlier_doi"
    if any(counts[1][v] > 1 for v in row["doi"]):
        return "shared_doi"
    if not row["venue"]:
        return "missing_journal"
    if row["venue"] in banned:
        return "prior_venue"
    return "included"


def frequency(rows):
    venues = Counter(r["venue"] for r in rows)
    return dict(count=len(rows), no_doi=sum(not r["doi"] for r in rows),
                no_year=sum(r["year"] is None for r in rows),
                capacity={str(n):sum(v >= n for v in venues.values()) for n in (1, 6, 12, 24, 48)})


def report(rows, prior):
    counts = (Counter(r["title"] for r in rows if r.get("title")),
              Counter(item for r in rows for item in r.get("doi", [])))
    chosen, flow = [], Counter()
    for row in rows:
        category = classify(row, counts, prior)
        flow[category] += 1
        if category == "included":
            chosen.append(row)
    subgroups = {}
    for name, group in (("all", chosen), ("manual",[r for r in chosen if r["manual"]]),
                        ("manual_literal",[r for r in chosen if r["manual"] and r["literal"]])):
        subgroups[name] = dict(overall=frequency(group),
                               fitted=frequency([r for r in group if r["venue"] in prior[4]]),
                               fresh=frequency([r for r in group if r["venue"] not in prior[4]]))
    return dict(flow=dict(flow), nested=subgroups, title_literal=sum(r["literal"] for r in chosen),
                missing=sum(bool(r.get("missing")) for r in rows), books=sum(bool(r.get("book")) for r in rows))


def main(live):
    numbers, prior = s.roster()
    records = s.read_sample(numbers, live)
    s.require(len(records) == len(set(numbers)) == s.N, "Sample size")
    summary = report(records, prior)
    log = s.LOG.read_bytes()
    events = [json.loads(x) for x in log.splitlines()]
    summary.update(terms="Courtesy of the U.S. National Library of Medicine. Historical snapshot.",
                   log=s.key(log), sample=s.key(s.encoded(numbers)), records=s.key(s.encoded(records)),
                   requests=dict(Counter(r["stage"] for r in events)))
    if live:
        s.save(s.frame.HERE/"scope.json", summary)
        s.save(s.frame.HERE/"scope_log.json", events)
    s.require(json.loads((s.frame.HERE/"scope.json").read_bytes()) == summary and
              json.loads((s.frame.HERE/"scope_log.json").read_bytes()) == events, "Replay failed")
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect", action="store_true")
    main(parser.parse_args().collect)
