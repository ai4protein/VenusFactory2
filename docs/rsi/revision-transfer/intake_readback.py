"""Reconcile public page counts, failures and disjoint allocation without paper keys."""
from collections import Counter
from datetime import datetime, timedelta
import re

from source import AREA, SUBJECTS, periods, read, require, sha


def count(n):
    require(type(n) is int and n >= 0)
    return n


def stamp(value):
    t = datetime.fromisoformat(value)
    require(t.utcoffset() == timedelta(0))
    return t


def counts(table):
    return sum(count(n) for n in table.values())


def verify_pages(catalog):
    groups, timing = catalog["groups"], catalog["timing"]
    require(len(groups) == 44)
    previous, end = stamp(timing["first"]), stamp(timing["last"])
    require(previous < end and count(timing["minimum_us"]) >= 2_000_000)
    failed, attempts, versions = Counter(), 0, Counter()
    errors = Counter()
    for entry in timing["incomplete"]:
        match = re.fullmatch(r"part-([0-9]{2})-([0-9]{4})-try([0-9]{2,3})[.]json", entry["file"])
        require(match and entry["status"] in ("network", "schema", "status"))
        index, cursor, trial = map(int, match.groups())
        require(index < len(groups) and cursor < groups[index]["versions"] and trial > 0)
        failed[index] += 1
        errors[entry["status"]] += 1
        if entry["status"] == "status":
            require(100 <= count(entry["http"]) <= 599)
        require(previous <= stamp(entry["started"]) <= stamp(entry["ended"]) <= end)
        previous = stamp(entry["ended"])
    require(len({r["file"] for r in timing["incomplete"]}) == sum(errors.values()))
    for k, (period, row) in enumerate(zip(periods(), groups, strict=True)):
        require(row["span"] == list(period))
        n, length = count(row["pages"]), count(row["versions"])
        require(0 < n <= length <= min(5000, 100*n))
        require(count(row["attempts"]) == n+failed[k])
        versions[period[0]] += length
        attempts += n+failed[k]
        errors["ok"] += n
    require(sum(versions.values()) == count(catalog["versions"]))
    require(attempts == count(timing["count"]) == counts(timing["statuses"]))
    require(timing["statuses"] == dict(errors))
    require(timedelta(microseconds=timing["minimum_us"]*(attempts-1)) <= end-stamp(timing["first"]))
    return dict(versions=dict(versions), pages=errors["ok"], attempts=attempts)


def verify_linkage(data, roster):
    works = count(data["works"])
    require(counts(data["statuses"]) == works and 0 < count(data["components"]) <= works)
    frequencies = data["hits"]
    require(len(frequencies) == 24 and {"window", "matched"} <= frequencies.keys())
    require(count(data["direct"]) <= min(works, counts(frequencies)))
    require(max(frequencies.values()) <= data["direct"])
    n, p, m, b = (count(data[k]) for k in ("eligible", "linked", "ambiguous", "both"))
    require(n == data["statuses"].get("candidate", 0))
    require(b <= min(p, m) and max(p, m) <= n)
    unique, copies, pairs, affected = (count(data[k]) for k in
                                       ("unique_pairs", "extra_rows", "repeated_pairs", "repeated_works"))
    require(works <= unique and affected <= works and affected <= pairs <= min(copies, unique))
    require((affected == 0) == (pairs == 0) == (copies == 0))
    repeated = count(data["repeat_component"])
    extra = count(data["excluded_for_repeat"])
    require(extra <= repeated <= n and repeated-extra <= p+m-b)
    require(affected or not repeated)
    require(n-(p+m-b)-extra == count(data["retained"]) == count(roster["used"])+count(roster["unused"]))


def verify_totals(roster):
    fit, bank = count(roster["fit"]), count(roster["bank"])
    require(fit == 2*(fit+bank)//3)
    require(len(roster["teaching"]) == 4 and all(count(x) <= 64 for x in roster["teaching"]))
    used = fit+bank+sum(roster["teaching"])
    valid_months = {f"{2024+i//12}-{1+i%12:02}" for i in range(30)}
    require(set(roster["evaluation"]) == set(SUBJECTS))
    require(roster["sufficient"] is (not roster["failures"]))
    for row in roster["evaluation"].values():
        months = row["months"]
        require(months.keys() <= valid_months and all(1 <= count(k) <= 16 for k in months.values()))
        require(counts(months) == count(row["targets"]))
        sizes = Counter()
        for n in months.values():
            if n >= 4:
                sizes["4"] += n//4
            if n % 4:
                sizes[str(n % 4)] += 1
        groups = count(row["groups"])
        require(row["sizes"] == dict(sizes) and sum(sizes.values()) == groups)
        missing, prior = count(row["unfilled"]), count(row["observations"])
        require(missing <= groups and missing <= 4*groups-prior <= 4*missing)
        used += row["targets"]+prior
    require(used == roster["used"])


def audit(source_pin, screen_pin):
    data = read(AREA/"collection.json", source_pin)
    selection = read(AREA/"eligibility.json", screen_pin)
    require(data["manifest"] == selection["source"])
    names = {"identity.py", "source.py", "receipts.py", "schema.py", "split_check.py",
             "screen.py", "PRIOR.md", "SAMPLING.md", "alias_bridge.py", "collection_audit.py",
             "history.json"}
    require(set(selection["methods"]) == names)
    for name in names:
        require(sha((AREA/name).read_bytes()) == selection["methods"][name])
    require(data["source"] == {k: selection["methods"][k] for k in ("SAMPLING.md", "receipts.py", "source.py")})
    summary = verify_pages(data)
    roster, links = selection["allocation"], selection["linkage"]
    require(count(links["unique_pairs"])+count(links["extra_rows"]) == data["versions"])
    require(selection["first_topic"].keys() <= set(SUBJECTS))
    require(counts(selection["first_topic"]) <= links["retained"])
    require(sorted(links["hits"]) == read(AREA/"history.json")["all_sources"])
    verify_linkage(links, roster)
    verify_totals(roster)
    return summary, links, roster
