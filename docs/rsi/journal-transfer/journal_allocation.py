"""Verify public bounds and the protected allocation before any utility is evaluated."""

import json
import sys

import journal_source as source
import scale_roles as role
import journal_screen as eligible
import heading_history as h
from transport import need, digest, pack, write

ROOT = source.ROOT
PLAN = ROOT / "identity.lock"
ROSTER = ROOT / "panels.json"
FILES = (
    "IDENTITY.md",
    "journal_screen.py",
    "journal_allocation.py",
    "test_journal_allocation.py",
)


def basis():
    paths = [
        *(ROOT / f for f in FILES),
        source.LOCK,
        source.SUMMARY,
        source.PRIOR / "scale_roles.py",
        source.b.ROOT / "heading_history.py",
        source.b.ROOT / "heading_screen.py",
        source.b.ROOT / "heading_roles.py",
        source.b.ROOT / "IDENTITY.md",
        h.verifier.OUTPUT,
        h.verifier.pairing.OUTPUT,
        h.verifier.pairing.BINDING,
        h.screen.REPORT,
        h.screen.RECENT,
        h.fields.PUB / "scope.json",
        h.fields.PUB / "scope_log.json",
    ]
    need(all(p.resolve() == p.absolute() and p.is_file() for p in paths))
    h.verifier.public()
    return dict(
        sample=source.seal(),
        files={p.relative_to(ROOT.parent).as_posix(): digest(p.read_bytes()) for p in paths},
        prior=h.verifier.witnesses(),
    )


def seal():
    raw = PLAN.read_bytes()
    need(not PLAN.is_symlink() and raw == pack(basis()))
    return digest(raw)


def check_historical(count, stats):
    both = stats.get("old_role", 0)
    smaller = stats.get("first_role", 0)
    larger = stats.get("second_role", 0)
    need(all(type(v) is int and 0 <= v <= count for v in (smaller, larger, both)))
    need(max(smaller, larger) <= both <= smaller + larger)


def require_counts(table, n):
    need(all(type(v) is int and 0 < v <= n for v in table.values()))


def validate_overlap(flow):
    """The count-only calendar exploration did not inspect any retrieval utility."""
    n = flow["frame"]["projected"]
    need(type(n) is int and n > 0)
    ordered = flow["ordered"]
    need(set(ordered) <= set(eligible.SEQUENCE))
    require_counts(ordered, n)
    need(ordered["assigned"] == sum(source.WORKS))
    need(sum(ordered.values()) == n)
    need(ordered["admitted"] == 147055)
    need(
        sum(ordered.get(f, 0) for f in eligible.SEQUENCE[-3:])
        == flow["before_duplicates"]
        == 180772
    )
    need(flow["signatures"] == sum(source.NAMES))
    a, b = flow["citations"], flow["signatures"]
    need(max(a, b) <= flow["combined_names"] == 190272 <= a + b)
    matches = flow["author_matches"]
    for f in ("citation_author", "linkage_author"):
        need(
            ordered.get(f, 0)
            <= matches.get(f, 0)
            <= sum(ordered.get(c, 0) for c in eligible.SEQUENCE[: eligible.SEQUENCE.index(f) + 1])
        )
    need(matches.get("linkage_author", 0) >= ordered["assigned"] + ordered.get("linkage_author", 0))
    fields = flow["repeated_fields"]
    need(set(fields) <= {"med", "pmc", "unicode", "ascii", "doi"})
    require_counts(fields, ordered.get("repeated", 0))
    require_counts(flow["older_fields"], flow["before_duplicates"])
    need(sum(fields.values()) >= ordered.get("repeated", 0))
    need(sum(flow["older_fields"].values()) >= ordered.get("earlier_inventory", 0))
    for bound, stats in zip(
        flow["population"]["counts"], flow["historical_components"], strict=True
    ):
        check_historical(bound, stats)
        need(set(stats) == {"old_role", "first_role", "second_role"})


BANDS = {
    "fit": (0, 20),
    "first_four": (20, 404),
    "fifth": (404, 500),
    "adapt": (500, 524),
    "terminal": (524, 661),
}


def coverage(book, indicators):
    order = role.ordered(book)
    need(len(order) == 661)
    data = {}
    for name, (start, end) in BANDS.items():
        history = 0
        tied = 0
        years = []
        for label in order[start:end]:
            phase, panels = book[label]
            need(phase == int(start >= 500))
            history += int("old_role" in indicators[label])
            a, b = panels
            tied += int(max(r.year for r in a) == min(r.year for r in b))
            years.extend(r.year for r in (*a, *b))
        data[name] = dict(
            components=end - start,
            prior=history,
            new=end - start - history,
            tied=tied,
            first=min(years),
            last=max(years),
        )
    return data


def verify_bands(rows, selected):
    need(set(BANDS) == set(rows))
    for name, (start, end) in BANDS.items():
        data = rows[name]
        need(set(data) == {"components", "prior", "new", "tied", "first", "last"})
        need(all(type(n) is int and n >= 0 for n in data.values()))
        need(data["prior"] + data["new"] == data["components"] == end - start)
        need(data["tied"] <= end - start)
        low, high = (1980, 2000) if end <= 500 else (2001, 2006)
        need(low <= data["first"] <= data["last"] <= high)
    for i, hist in enumerate(selected["historical_journals"]):
        need(
            hist["old_role"]
            == sum(rows[k]["prior"] for k, (a, b) in BANDS.items() if int(a >= 500) == i)
        )
    need(sum(r["tied"] for r in rows.values()) == selected["boundaries"].get("tied", 0))


def validate(facts, size):
    selected = facts["selected"]
    counts = selected["counts"]
    verify_bands(facts["coverage"], selected)
    need(counts == [500, 161] and size == sum(source.SIZES))
    need(facts["allocation"]["candidates"] == [701, 615] and facts["allocation"]["shared"] == 492)
    need([x["old_role"] for x in selected["historical_journals"]] == [324, 110])
    positions = selected["positions"]
    need(len(positions) == sum(counts) and selected["signatures"] >= len(positions) * 24)
    all_slots = set()
    for j, row in enumerate(positions):
        need(set(row) == {"phase", "panels"} and row["phase"] == int(j >= counts[0]))
        need(type(row["phase"]) is int and len(row["panels"]) == 2)
        for panel in row["panels"]:
            need(len(panel) == role.SIZE)
            for slot in panel:
                need(type(slot) is int and 0 <= slot < size and slot not in all_slots)
                all_slots.add(slot)
    need(len(all_slots) == selected["selected_articles"] == sum(counts) * 24)
    need(all_slots.isdisjoint(source.selected()))
    need(selected["query_capacity"] == sum(counts) * 17)
    need(set(selected["boundaries"]) <= {"tied", "separated"})
    require_counts(selected["boundaries"], sum(counts))
    need(sum(selected["boundaries"].values()) == sum(counts))
    validate_overlap(facts["flow"])
    for n, flags, bounds in zip(
        counts, selected["historical_journals"], facts["flow"]["historical_components"], strict=True
    ):
        check_historical(n, flags)
        need(all(flags.get(key, 0) <= number for key, number in bounds.items()))
        need(all(type(v) is int and 0 < v <= n for v in flags.values()))
    groups = role.group_sizes(counts)
    need(pack(groups) == pack(selected["groups"]) and selected["ready"] is (groups is not None))
    mapping = role.rotations(groups, sum(counts))
    need(digest(pack(mapping)) == selected["rotation"] and len(mapping) == selected["assignments"])
    flow, split = facts["flow"], facts["allocation"]
    need(split["counts"] == counts and split["signatures"] == selected["signatures"])
    need(sum(split["disposition"].values()) == sum(split["candidates"]) - split["shared"])
    need(split["disposition"].get("selected", 0) == sum(counts))
    need(
        flow["population"]["eligible"] == split["candidates"]
        and flow["population"]["shared"] == split["shared"]
    )
    need(sum(flow["population"]["counts"]) == flow["ordered"].get("admitted", 0))
    need(flow["frame"]["records"] == size)
    need(all(n <= m for n, m in zip(counts, split["candidates"], strict=True)))
    need(
        all(
            x["selected"] == n if n else not x.get("selected")
            for n, x in zip(counts, split["attempts"], strict=True)
        )
    )


def public():
    table = source.report()
    need(pack(table) == source.SUMMARY.read_bytes())
    data = ROSTER.read_bytes()
    facts = json.loads(data)
    need(not ROSTER.is_symlink() and pack(facts) == data)
    need(facts["basis"] == seal() and facts["metadata"] == digest(pack(table)))
    need(facts["flow"]["frame"]["projected"] == table["flow"]["projected"])
    validate(facts, table["records"])
    return facts


def reconstruct(save=False):
    pin = seal()
    if save:
        need(not ROSTER.exists() and not ROSTER.is_symlink())
    population, indicators, flow = eligible.process()
    book, stats = role.assign(population)
    record = role.audit(book, stats, indicators)
    stats = dict(
        allocation=stats,
        coverage=coverage(book, indicators),
        flow=flow,
        selected=record,
        basis=pin,
        metadata=digest(source.SUMMARY.read_bytes()),
    )
    validate(stats, flow["frame"]["records"])
    need(pin == seal())
    if save:
        write(ROSTER, stats)
    need(pack(public()) == pack(stats))
    return stats


def compact(facts):
    item = facts["selected"]
    print(
        "roles", item["counts"], "qualified", item["ready"], "articles", item["selected_articles"]
    )
    print("admission", facts["flow"]["ordered"], facts["flow"]["population"])
    print("assignments", facts["allocation"]["disposition"], item["boundaries"])
    print("digest", digest(pack(facts)))


if __name__ == "__main__":
    sys.addaudithook(source.protect)
    sys.addaudithook(h.verifier.pairing.protected)
    argv = sys.argv[1:]
    if argv == ["--freeze"]:
        need(not any(p.is_symlink() or p.exists() for p in (PLAN, ROSTER)))
        write(PLAN, basis())
        print("identity", seal())
    elif argv in (["--build"], ["--check"]):
        compact(reconstruct(argv == ["--build"]))
    elif argv == ["--public"]:
        compact(public())
    else:
        raise SystemExit("Use --freeze, --build, --check or --public")
