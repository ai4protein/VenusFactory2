"""Outcome-blind eligibility of MED records for the indexing-delay study."""
from collections import Counter
from datetime import date
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent/"version-links"))
from reader import digest, require
from residue import overlap
from screen import components


FIELDS = {"number", "year", "title", "doi", "venue", "date", "electronic", "indexed",
          "links", "others", "ambiguous", "literal", "elife"}
SURVEY_VENUE = digest("101579614")


def _validate(row):
    require(type(row) is dict and row.keys() == FIELDS, "MED projection schema")
    require(type(row["number"]) is str and row["number"].isdecimal()
            and type(row["year"]) is int, "MED number or year")
    require(all(type(row[k]) is bool for k in ("literal", "elife", "ambiguous")), "MED flags")
    require(all(type(row[k]) is list and all(type(i) is str for i in row[k])
                for k in ("links", "others")), "MED relation lists")
    require(all(type(row[k]) is str for k in ("title", "doi", "venue")), "MED aliases")
    for key in ("date", "electronic", "indexed"):
        stamp = row[key]
        require(type(stamp) is str, "MED date type")
        if stamp:
            try:
                canonical = date.fromisoformat(stamp).isoformat()
            except ValueError:
                raise ValueError("Invalid MED date") from None
            require(canonical == stamp, "Noncanonical MED date")


def _reason(group, prior, probe, previous):
    identifiers, med, preprints = group
    require(med and not preprints, "MED records expected")
    # Validate the entire component, including referenced but unreturned IDs.
    seen = overlap(group, previous)
    old_ids, old_titles, old_dois, banned, _ = prior
    if identifiers & old_ids:
        return "known_number"
    if any(bytes.fromhex(m["title"]) in old_titles for m in med if m["title"]):
        return "known_title"
    if any(m["doi"] in old_dois for m in med if m["doi"]):
        return "known_doi"
    if any(digest(i.casefold()) in probe for i in identifiers) or any(
            m[k] in probe for m in med for k in ("title", "doi") if m[k]):
        return "schema"
    for key in ("numbers", "titles", "dois"):
        if seen[key]:
            return "previous_"+key
    if any(m["elife"] or m["venue"] == SURVEY_VENUE for m in med):
        return "survey_publisher"
    if any(not m["venue"] for m in med):
        return "missing_journal"
    if any(m["venue"] in banned for m in med):
        return "evaluated_journal"
    if seen["eligible_venue"] and seen["excluded_venue"]:
        return "previous_both_venues"
    if seen["eligible_venue"]:
        return "previous_eligible_venue"
    if seen["excluded_venue"]:
        return "previous_excluded_venue"
    if len(med) != 1:
        return "multiple_records"
    m = med[0]
    if m["links"] or m["others"] or m["ambiguous"]:
        return "ambiguous_link"
    if not m["title"]:
        return "missing_title"
    if not m["doi"]:
        return "missing_doi"
    if not m["literal"]:
        return "nonliteral"
    if not m["date"] or not m["electronic"]:
        return "missing_publication_date"
    if m["date"] != m["electronic"]:
        return "publication_disagreement"
    if not m["indexed"]:
        return "missing_index_date"
    return "eligible"


def _summary(rows, training):
    venues = Counter(r["venue"] for r in rows if r["venue"])
    sizes = Counter(venues.values())
    old = venues.keys() & training
    count = sum(venues[v] for v in old)
    return dict(records=len(rows), missing_venue=len(rows)-sum(venues.values()),
                journals=len(venues), largest=max(sizes, default=0),
                histogram={str(n): sizes[n] for n in sorted(sizes)},
                training_records=count, training_journals=len(old),
                training_record_rate=count/len(rows) if rows else None,
                training_journal_rate=len(old)/len(venues) if venues else None)


def screen(records, prior, probe, previous):
    """Return unchanged eligible rows and a public, first-exclusion flow.

    The journal histogram maps record count to number of known journals.
    Training overlap uses all records and all known journals, respectively.
    Empty denominators give null. Index dates are never compared to publication.
    """
    for row in records:
        _validate(row)
    eligible, groups, flow = [], Counter(), Counter()
    for group in components(records, {}):
        reason = _reason(group, prior, probe, previous)
        groups[reason] += 1
        flow[reason] += len(group[1])
        if reason == "eligible":
            eligible.extend(group[1])
    eligible.sort(key=lambda r: int(r["number"]))
    require(sum(flow.values()) == len(records) and len(eligible) == groups["eligible"],
            "incomplete screening partition")
    return eligible, dict(components=dict(sorted(groups.items())), flow=dict(sorted(flow.items())),
                          all=_summary(records, prior[4]), eligible=_summary(eligible, prior[4]))
