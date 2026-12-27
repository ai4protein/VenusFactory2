"""Freeze whole development components for exclusion from future linkage studies.

Number sets include unreturned IDs. Titles and DOIs exist only for projected
records. Venue overlap is separate from document overlap. This layer supplements
the older history and schema exclusions, never replaces them.
"""
from collections import Counter
from dataclasses import dataclass
import json
import re

import reader
import screen
from reader import digest, require, wire


VERSION = "version-links-residue-v1"
SOURCES = ("screen.json", "dated_collection.json", "dated_log.json", "cursor_failure.json",
           "inventory.json", "relations.json", "probe_aliases.json")
NUMBER = re.compile(r"(?:PPR)?[1-9][0-9]{0,10}")
HASH = re.compile(r"[0-9a-f]{64}")


@dataclass(frozen=True)
class Exclusions:
    numbers: frozenset[str]
    titles: frozenset[str]
    dois: frozenset[str]
    eligible_venues: frozenset[str]
    excluded_venues: frozenset[str]


def keys(component):
    """Reduce a raw screen.components group to membership and nonempty alias sets."""
    ids, med, pre = component
    members, titles, dois, venues = set(), set(), set(), set()
    for row in med+pre:
        members.add(row["number"])
        for k in ("links", "others", "family"):
            members.update(row.get(k, ()))
        if row["title"]:
            titles.add(row["title"])
        if row["doi"]:
            dois.add(row["doi"])
    venues.update(r["venue"] for r in med if r["venue"])
    require(members == ids and members and all(NUMBER.fullmatch(k) for k in members),
            "incomplete or invalid component IDs")
    require(all(HASH.fullmatch(k) for k in titles | dois | venues), "invalid component fingerprints")
    return dict(numbers=sorted(members), titles=sorted(titles), dois=sorted(dois), venues=sorted(venues))


def index(groups):
    """Verify disjoint component IDs and within-field aliases. Journals may repeat."""
    seen = {k:set() for k in ("numbers", "titles", "dois")}
    venues = {True:set(), False:set()}
    last = ""
    for g in groups:
        require(set(g) == set(seen) | {"venues", "eligible"} and type(g["eligible"]) is bool,
                "component schema")
        for name in (*seen, "venues"):
            values = g[name]
            pattern = NUMBER if name == "numbers" else HASH
            require(type(values) is list and all(type(v) is str and pattern.fullmatch(v) for v in values)
                    and values == sorted(set(values)), "invalid alias set")
            if name in seen:
                require(seen[name].isdisjoint(values), "shared aliases across components")
                seen[name].update(values)
        require(g["numbers"] and g["numbers"][0] > last, "component order")
        last = g["numbers"][0]
        venues[g["eligible"]].update(g["venues"])
    return Exclusions(*(frozenset(v) for v in (*seen.values(), venues[True], venues[False])))


def overlap(component, prior):
    """Compare an entire future group before excluding any of its member records.

    A true 'document' blocks the whole component. The two journal flags can
    coincide. For entirely unseen journals require both flags to be false in
    addition to applying all older history rules and checking for missing venues.
    """
    values = keys(component)
    hits = {k: not getattr(prior, k).isdisjoint(values[k]) for k in ("numbers", "titles", "dois")}
    return dict(**hits, document=any(hits.values()),
                eligible_venue=not prior.eligible_venues.isdisjoint(values["venues"]),
                excluded_venue=not prior.excluded_venues.isdisjoint(values["venues"]))


def positions(papers, pre):
    """Count MED dates once per paper, temporal order once per incoming link."""
    years, ordering = Counter(), Counter()
    for m in papers:
        stamp = m["date"]
        y = str(m["year"])
        years["missing" if not stamp else "earlier" if stamp[:4] < y
              else "later" if stamp[:4] > y else "same"] += 1
        for k in m["links"]:
            if k not in pre:
                ordering["unresolved"] += 1
                continue
            when = pre[k]["date"]
            ordering["missing_date" if not stamp or not when else "same_day" if when == stamp
                     else "preprint_later" if when > stamp else "preprint_earlier"] += 1
    return dict(med=len(papers), first_year_vs_med_year=dict(years),
                named_edges=sum(ordering.values()), preprint_vs_med=dict(ordering))


def membership(pre):
    """Size includes the forced self ID. An unflagged singleton is inconclusive."""
    table = {"flagged":Counter(), "unflagged":Counter()}
    dangling = Counter()
    affected = 0
    for row in pre.values():
        name = "flagged" if row["family_missing"] else "unflagged"
        table[name][str(len(row["family"]))] += 1
        absent = {k for k in row["family"] if k not in pre}
        dangling.update(absent)
        affected += bool(absent)
    return dict(ppr_records=len(pre), family_size_including_self=table,
                records_with_unobserved_members=affected, distinct_unobserved_members=len(dangling),
                unobserved_member_occurrences=sum(dangling.values()),
                first_date_missing=sum(not row["date"] for row in pre.values()),
                first_date_after_2021=sum(row["date"] > "2021-12-31" for row in pre.values()))


def build(papers, pre, prior, probe):
    """Collect every component and diagnose the original eligibility criteria."""
    groups, admitted, selected = [], [], {}
    flow, reasons = Counter(), Counter()
    observed = {m["number"] for m in papers} | pre.keys()
    require(len(observed) == len(papers)+len(pre), "nonunique observed ID")
    only_flag = 0
    for component in screen.components(papers, pre):
        _, med, ppr = component
        reason = screen.reason(component, prior, probe)
        reasons[reason] += 1
        flow[reason] += len(med)
        eligible = reason == "eligible"
        groups.append(dict(**keys(component), eligible=eligible))
        if eligible:
            admitted.extend(med)
            selected[ppr[0]["number"]] = ppr[0]
        elif (reason == "ambiguous_link" and len(med) == len(ppr) == 1
              and ppr[0]["family_missing"]):
            # Diagnostic only. Clear one bit on a copy and retain every other exclusion.
            test = (component[0], med, [dict(ppr[0], family_missing=False)])
            only_flag += screen.reason(test, prior, probe) == "eligible"
    groups.sort(key=lambda g:g["numbers"][0])
    bank = index(groups)
    require(sum(flow.values()) == len(papers) and observed <= bank.numbers
            and len(admitted) == len(selected), "component coverage")
    dangling = bank.numbers - observed
    yes, no = bank.eligible_venues, bank.excluded_venues
    stats = dict(components=dict(reasons), flow=dict(flow), only_family_flag=only_flag,
                 numbers=len(bank.numbers), dangling_med=sum(k.isdecimal() for k in dangling),
                 dangling_ppr=sum(k.startswith("PPR") for k in dangling),
                 titles=len(bank.titles), dois=len(bank.dois),
                 venues=dict(eligible_only=len(yes-no), excluded_only=len(no-yes),
                             both=len(yes & no), all=len(yes | no)),
                 all=dict(**membership(pre), **positions(papers, pre)),
                 eligible=dict(**positions(admitted, selected),
                               with_unobserved_family_members=sum(
                                   any(k not in pre for k in p["family"]) for p in selected.values())))
    return groups, stats


def public(name):
    path = reader.BASE/name
    require(path.is_file() and not path.is_symlink(), "missing public receipt")
    return path.read_bytes().replace(b"\r\n", b"\n")


def bindings():
    return {name:digest(public(name)) for name in SOURCES}


def private(name):
    path = reader.PRIVATE/name
    require(not reader.PRIVATE.is_symlink() and path.is_file() and not path.is_symlink(),
            "missing private projection")
    return path.read_bytes()


def load():
    """Load the checked exclusion index without opening any data pages."""
    report = json.loads(public("residue.json"))
    require(report["version"] == VERSION and report["sources"] == bindings(), "source mismatch")
    data = private("residue.json")
    require(digest(data) == report["inventory"], "private inventory mismatch")
    archive = json.loads(data)
    require(archive["version"] == VERSION and archive["sources"] == report["sources"],
            "unbound residue")
    return index(archive["groups"])


def run(prior=None):
    """Run after screen.py, optionally reusing an already loaded history in memory."""
    import history
    from check_dated import verify_closed
    from recover import collect

    sources = bindings()
    report = json.loads(public("screen.json"))
    require(report["source"] == sources["dated_collection.json"]
            and digest(private("eligible.json")) == report["pairs"], "screen provenance")
    receipt = verify_closed()
    papers, pre = collect(False)
    require(digest(wire(papers)) == receipt["med_projection"]
            and digest(wire(pre)) == receipt["preprint_projection"], "collection mismatch")
    if prior is None:
        prior = history.load()
    require(history.summary(prior) == report["history"], "previous fingerprint")
    probe = screen.schema()
    _, replay = screen.screen(papers, pre, prior, probe)
    require(wire(dict(replay, source=report["source"], history=report["history"])) == wire(report),
            "original selection changed")
    groups, stats = build(papers, pre, prior, probe)
    require(stats["flow"] == report["flow"] and stats["components"] == report["components"]
            and sources == bindings(), "screen or receipt drift")
    archive = dict(version=VERSION, sources=sources, groups=groups)
    output = dict(version=VERSION, sources=sources, inventory=digest(wire(archive)), statistics=stats)
    reader.save(reader.PRIVATE/"residue.json", archive)
    reader.save(reader.BASE/"residue.json", output)
    load()
    return output


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, indent=2))
