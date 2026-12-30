"""Build the external article assignment from author signatures, years and journal identity."""
from collections import Counter
from pathlib import Path
import sys

import origin_audit as old

HERE = Path(__file__).resolve().parent
EVAL = HERE.parent / "journal-evaluation"
sys.path.insert(0, str(EVAL))
import eval_strata as prior  # noqa: E402
from transport import digest, need, pack  # noqa: E402

A = prior.a
PILOT = HERE / "capacity_pilot.json"
PANEL = HERE / "roster.json"
PILOT_PIN = "8305e564317ab46829a6bb7baab5bc333ee9a8e2b58ce69e591830aa8f7a27a9"
TOTAL = 256
LEARN = 24


def basis():
    return {
        f.name: old.pin(f)
        for f in (
            HERE / "SAMPLE.md", HERE / "capacity_pilot.py", PILOT,
            HERE / "origin_audit.py", HERE / "assignment.py", HERE / "test_assignment.py",
        )
    }


def original_assignment():
    need(old.pin(A.ROSTER) == old.ROSTER)
    facts = A.public()
    groups, flags, flow = A.eligible.process()
    book, counts = A.role.assign(groups)
    need(old.pin(A.ROSTER) == old.ROSTER)
    need(pack(counts) == pack(facts["allocation"]) and pack(flow) == pack(facts["flow"]))
    need(pack(A.coverage(book, flags)) == pack(facts["coverage"]))
    need(pack(A.role.audit(book, counts, flags)) == pack(facts["selected"]))
    previous = {g: i for i, g in enumerate(A.role.ordered(book))}
    previous.update({g: -1 for g in flags if g not in book and
                     set(flags[g]).intersection({"old_role", "first_role", "second_role"})})
    taken, authors = set(), set()
    for _, sides in book.values():
        for side in sides:
            for v in side:
                need(v.slot not in taken and authors.isdisjoint(v.authors))
                taken.add(v.slot)
                authors.update(v.authors)
    need(len(taken) == 15864 and len(authors) == 56789)
    return groups, previous, taken, authors


def late_only(groups, taken, authors):
    counts, remaining = Counter(), {}
    for (p, g), rows in groups.items():
        if p != 1:
            continue
        for v in rows:
            need(2001 <= v.year <= 2006 and v.component == g)
            if v.slot in taken:
                counts["assigned"] += 1
            elif not authors.isdisjoint(v.authors):
                counts["linked_author"] += 1
            else:
                counts["remaining"] += 1
                remaining.setdefault(g, []).append(v)
    return counts, remaining


def choose(remaining, previous, unseen):
    candidates = {g for g, rows in remaining.items() if len(rows) >= 24}
    if unseen:
        candidates.difference_update(previous)
    book, authors, report = {}, set(), Counter()
    for g in A.role.order(candidates, "external-journal-audit"):
        result, _ = A.role.attempt(remaining[g], authors)
        if result is None:
            continue
        selected, names = result
        need(len(names) == sum(len(r.authors) for r in selected))
        need(authors.isdisjoint(names) and all(r.component == g for r in selected))
        authors.update(names)
        left, right = A.role.panels(selected)
        need(len(left) == len(right) == 12)
        book[g] = (left, right)
        report["groups"] += 1
        report["never_in_a_panel"] += int(g not in previous)
        report["absent_last_allocation"] += int(previous.get(g, -1) < 0)
        report["separated_year"] += int(max(r.year for r in left) < min(r.year for r in right))
    return book, authors, dict(
        scope="unseen" if unseen else "all", candidates=len(candidates),
        selected=report, signatures=len(authors),
    )


def role(i):
    need(type(i) is int and 0 <= i < 661)
    if i < 20:
        return "fit"
    if i < 404:
        return "authoring"
    if i < 500:
        return "reserved"
    return "prior_late"


def ordering(book, previous, n=LEARN):
    need(set(book) <= set(previous) and 0 < n < len(book))
    ranked = A.role.order(book, "external-transfer-support")
    ranked.sort(key=lambda g: int(previous[g] >= 404))
    support = ranked[:n]
    target = A.role.order(set(book) - set(support), "external-transfer-target")
    need(len(support) == n and len(set(support + target)) == len(book))
    return support + target


def report(book, previous):
    records, tags = [], []
    for g in ordering(book, previous):
        left, right = book[g]
        year_a, year_b = max(r.year for r in left), min(r.year for r in right)
        need(2001 <= year_a <= year_b <= 2006)
        tags.append([role(previous[g]), int(year_a == year_b)])
        records.append({"panels": [[r.slot for r in side] for side in (left, right)]})
    totals = []
    for band in (tags[:LEARN], tags[LEARN:]):
        totals.append(dict(n=len(band), roles=Counter(k for k, _ in band),
                           tied=sum(tie for _, tie in band)))
    return dict(positions=records, strata=tags, summary=totals)


def construct():
    old.sealed()
    fixed = basis()
    pilot = old.locked(PILOT, PILOT_PIN)
    groups, prior_roles, taken, authors = original_assignment()
    count, remaining = late_only(groups, taken, authors)
    need(len(taken) == 15864 and count["remaining"] == 37795)
    _, _, empty = choose(remaining, prior_roles, True)
    book, signatures, full = choose(remaining, prior_roles, False)
    need(pack(dict(source=old.ROSTER, excluded_signatures=len(authors), eligible_late=count,
                   capacity=[empty, full])) == pack(pilot))
    need(len(book) == TOTAL and len(signatures) == 32039 and signatures.isdisjoint(authors))
    record = report(book, prior_roles)
    loc = [i for line in record["positions"] for side in line["panels"] for i in side]
    need(len(loc) == len(set(loc)) == 6144 and not taken.intersection(loc))
    need(set(loc).isdisjoint(A.source.selected()))
    need(all(type(x) is int and 0 <= x < 7470000 for x in loc))
    need(fixed == basis())
    old.sealed()
    return dict(basis=fixed, origin=old.ROSTER, **record)


def run(write):
    prior.identity_only()
    body = construct()
    if write:
        with PANEL.open("xb") as stream:
            stream.write(pack(body))
    need(old.pin(PANEL) == digest(pack(body)))
    print("roster", old.pin(PANEL), "unscored", len(body["positions"]), flush=True)
    print(pack(body["summary"]).decode("ascii"), flush=True)


if __name__ == "__main__":
    need(sys.argv[1:] in (["--write"], ["--check"]))
    run(sys.argv[1:] == ["--write"])
