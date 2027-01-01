"""Apply multi-label exclusions first, then report exclusive and overlapping reasons."""
from collections import Counter

from archive_client import need
from prior_pool import previous

CHECKS = ("metadata", "identifier_conflict", "notice", "no_title", "language", "no_abstract",
          "topic", "keywords", "serial", "author", "short")
SOURCE = {"identities": "identities", "expanded": "expanded", "additional_intake": "additional",
          "web": "web", "common_edit": "common_edit"}
HISTORY = previous.prior.screen_index.ORDER[1:]
STEPS = (*CHECKS, "duplicate", *SOURCE, *HISTORY)


def classify(rows, prior, historical):
    need(len(STEPS) == len(set(STEPS)) and set(HISTORY) == set(historical))
    need(set(SOURCE).isdisjoint(historical))
    need(len(rows) == len({r["number"] for r in rows}))
    counts = Counter()
    for row in rows:
        need(row["keys"] and row["keys"] == sorted(set(row["keys"])))
        need(set(row["flags"]) <= set(CHECKS))
        counts.update(row["keys"])
    sets = {k: set(prior[v]) for k, v in SOURCE.items()}
    sets["duplicate"] = {key for key, n in counts.items() if n > 1}
    sets.update(historical)
    output = []
    for row in rows:
        reasons = set(row["flags"])
        reasons.update(label for label, aliases in sets.items() if not aliases.isdisjoint(row["keys"]))
        ordered = [reason for reason in STEPS if reason in reasons]
        need(set(ordered) == reasons)
        output.append(dict(row, reasons=ordered, reason=ordered[0] if ordered else "eligible"))
    return output


def totals(rows):
    primary = Counter(r["reason"] for r in rows)
    all_hits = Counter(k for r in rows for k in r["reasons"])
    need(sum(primary.values()) == len(rows) and set(primary) <= set(STEPS) | {"eligible"})
    need(all(primary[k] <= all_hits[k] for k in STEPS))
    return dict(input=len(rows), first={k: primary[k] for k in (*STEPS, "eligible")},
                multiple=sum(len(r["reasons"]) > 1 for r in rows),
                any_match={k: all_hits[k] for k in STEPS})


def summary(rows, received):
    need(0 < len(rows) == sum(received.values()) <= 28800)
    all_records = totals(rows)
    years = {}
    for y in range(2016, 2026):
        data = totals([r for r in rows if r["year"] == y])
        need(data["input"] == received.get(str(y), 0))
        years[str(y)] = data
    need(sum(entry["input"] for entry in years.values()) == all_records["input"])
    for part in ("first", "any_match"):
        for k, v in all_records[part].items():
            need(sum(entry[part][k] for entry in years.values()) == v)
    return dict(years=years, total=all_records)
