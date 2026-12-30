"""Outcome-free historical exclusions. Only the bibliographic identity fields survive."""
from collections import Counter, defaultdict
from dataclasses import dataclass
import json
import re
import sys

import handoff_reconcile as schedule
import blind
import check_series
from access_xml import inspect
from identity import key, roster
from legacy import offline
import open_data
import pairs
import projection
import screen
import series
from transport import digest, lines, need, pack


@dataclass
class History:
    frame: list
    roles: dict
    authors: set
    markers: list
    audit: dict


def strict_events(events):
    """Catch additional transactions after a positive response for any page."""
    previous, done = {}, set()
    pending = None
    for event in events:
        query = event["query"]
        i = event["attempt"]
        need(type(i) is int and 1 <= i <= 3 and query not in done)
        if event["event"] == "start":
            need(pending is None and previous.get(query, 0) + 1 == i)
            pending = (query, i)
            previous[query] = i
        else:
            need(pending == (query, i))
            need(event["event"] in ("ok", "failed", "interrupted"))
            need(event.get("status") not in (401, 403, 429))
            if event["event"] == "ok":
                done.add(query)
            pending = None
    need(pending is None and done == set(previous))
    return done


def complete_ledgers():
    prefix = strict_events(lines(schedule.frame.EVENTS))
    suffix = strict_events(lines(schedule.EVENTS))
    annual = strict_events(lines(schedule.counts.LOG))
    need(not annual.intersection(prefix | suffix) and not prefix.intersection(suffix))
    need(len(annual) == 7 and len(prefix) == 23)
    return [len(annual), len(prefix), len(suffix)]


def signatures(groups):
    need(isinstance(groups, list) and groups and len(groups) == len(set(groups)))
    need(all(re.fullmatch("[a-f0-9]{64}", s) for s in groups))
    return frozenset(groups)


def identities(block):
    """An article's authors are distinct people, its target groups distinct works."""
    authors = signatures(block["authors"])
    issn = set(block["issn"])
    need(issn and all(re.fullmatch("[0-9]{7}[0-9X]", n) for n in issn))
    targets = [signatures(t) for t in block["markers"]]
    need(len(targets) == block["contexts"] > 0)
    need(len(set().union(*targets)) == sum(map(len, targets)))
    return authors, issn, targets


def archive(row, receipt):
    """Verify only the saved projection. Never open a target position file."""
    need(receipt["request"] == key(open_data.location(row["c"])))
    path, _ = projection.files(row)
    need(path.is_file() and not path.is_symlink())
    raw = path.read_bytes()
    need(digest(raw) == receipt["projection"])
    block = json.loads(raw)
    need(block["contexts"] == receipt["contexts"])
    return identities(block)


def rebuild():
    pin = blind.pin()
    check_series.audit()
    population = roster()
    need(digest(pack(population)) == json.loads(screen.SUMMARY.read_bytes())["population"])
    pool = screen.load()
    plan = pairs.schedule(pool)
    bound = json.loads(series.LOCK.read_bytes())
    need(pack(plan.public()) == pack(bound["plan"]))
    # Map old labels to citing articles before adding any new serial links.
    labels = defaultdict(set)
    for j, (phase, slots) in plan.groups.items():
        journal = plan.records[slots[0]]["cluster"]
        need(all(plan.records[i]["cluster"] == journal for i in slots))
        labels[journal].add("scheduled")
    for group in plan.held:
        need(not labels[group])
        labels[group].add("pilot")
    positions = {}
    roles = defaultdict(set)
    for row in pool:
        positions[row["i"]] = row["cluster"]
    need(len(positions) == len(pool))
    authors, markers = set(), []
    extra_serials = {}
    projections = set()
    counts = Counter()
    for phase, log in enumerate(series.LOGS):
        data = json.loads(series.OUTPUTS[phase].read_bytes())
        for result in data["membership"]:
            for i, _ in result["papers"]:
                labels[plan.records[i]["cluster"]].add("selected")
                counts["selected_papers"] += 1
        done, pending, _, denied = inspect(lines(log))
        need(not pending and not denied)
        for i in sorted(done):
            receipt, row = done[i], plan.records[i]
            labels[row["cluster"]].add("requested")
            if receipt.get("reason") != "saved":
                counts["no_design"] += 1
                continue
            a, serials, t = archive(row, receipt)
            authors.update(a)
            added = serials.difference(row["serials"])
            if added:
                extra_serials[row["i"]] = added
            markers.extend(t)
            projections.add(projection.name(row))
            counts["designs"] += 1
            if len(t) < pairs.SLOTS:
                counts["small_designs"] += 1
    need(projections == {p.name for p in projection.DESIGN.iterdir()})
    for row in population:
        i = row["i"]
        if i in positions:
            roles[i].update(labels.get(positions[i], ()))
        if i in extra_serials:
            row["serials"] = sorted(set(row["serials"]) | extra_serials[i])
    by_role = Counter(label for tags in labels.values() for label in tags)
    counts.update(records=len(population), distinct_author_keys=len(authors), marker_groups=len(markers),
                  extra_serial_papers=len(extra_serials))
    need(by_role["scheduled"] == len(plan.groups) and by_role["pilot"] == len(plan.held))
    need(counts["selected_papers"] == 2 * by_role["selected"])
    need(pin == blind.pin())
    audit = dict(source=pin, old_journals=by_role, counts=counts, amended_frame=digest(pack(population)),
                 author_keys=digest(pack(sorted(authors))), markers=digest(pack([sorted(v) for v in markers])),
                 roles=digest(pack({k: sorted(v) for k, v in roles.items() if v})))
    return History(population, roles, authors, markers, audit)


if __name__ == "__main__":
    need(sys.argv[1:] == ["--check"])
    sys.addaudithook(offline)
    print(rebuild().audit)
