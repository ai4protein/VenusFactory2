"""Verify public bounds and the protected allocation before any utility is evaluated."""

import json
import sys

import scale_sample as source
import scale_roles as role
import scale_screen as eligible
import heading_history as h
from transport import need, digest, pack, write

ROOT = source.ROOT
PLAN = ROOT / "identity.lock"
ROSTER = ROOT / "panels.json"
FILES = (
    "IDENTITY.md",
    "scale_roles.py",
    "scale_screen.py",
    "scale_allocation.py",
    "test_scale_allocation.py",
)


def basis():
    paths = [
        *(ROOT / f for f in FILES),
        source.LOCK,
        source.OLD / "heading_history.py",
        source.OLD / "heading_screen.py",
        source.OLD / "heading_roles.py",
        source.OLD / "IDENTITY.md",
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


def validate_overlap(flow):
    """Public bounds complement, and cannot replace, a second pass over the projections."""
    n = flow["frame"]["unambiguous"]
    need(type(n) is int and n >= 0)
    before = flow["first"]
    need(
        set(before)
        == {
            "earlier_rows",
            "selected",
            "author_keys",
            "first_holder_matches",
            "first_holder_fields",
        }
    )
    need(
        (before["earlier_rows"], before["selected"], before["author_keys"])
        == (2520000, 12480, 65369)
    )
    need(all(type(before[k]) is int for k in ("earlier_rows", "selected", "author_keys")))
    previous = before["first_holder_matches"]
    labels = before["first_holder_fields"]
    need(set(labels) <= {"med", "pmc", "unicode", "ascii", "doi"})
    need(type(previous) is int and 0 <= previous <= n)
    need(all(type(x) is int and 0 < x <= previous for x in labels.values()))
    need(sum(labels.values()) >= previous)
    order = flow["ordered"]
    sequence = [
        "repeated",
        "earlier_inventory",
        "earlier_citations_or_pilot",
        "previous_linkage",
        "earlier_author",
        "previous_linkage_author",
        "admitted",
    ]
    need(set(order) <= set(sequence) and all(type(x) is int and 0 < x <= n for x in order.values()))
    need(sum(order.values()) == n)
    for k, observed in (
        ("previous_linkage", previous),
        ("earlier_author", flow["author_matches"]),
        ("previous_linkage_author", flow["previous_name_matches"]),
    ):
        need(type(observed) is int)
        max_matches = sum(order.get(key, 0) for key in sequence[: sequence.index(k) + 1])
        need(order.get(k, 0) <= observed <= max_matches)
    # Selected earlier venues must also carry the full-frame marker.
    venue = flow["historical_components"]
    need(len(venue) == 2)
    for count, by_source in zip(flow["population"]["counts"], venue, strict=True):
        need(set(by_source) == {"heading_frame", "heading_selected"})
        need(all(type(x) is int for x in by_source.values()))
        need(0 <= by_source["heading_selected"] <= by_source["heading_frame"] <= count)


def validate(facts, size):
    selected = facts["selected"]
    counts = selected["counts"]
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
    need(selected["query_capacity"] == sum(counts) * 17)
    need(sum(selected["boundaries"].values()) == sum(counts))
    validate_overlap(facts["flow"])
    for n, flags, bounds in zip(
        counts, selected["historical_journals"], facts["flow"]["historical_components"], strict=True
    ):
        need(flags.get("heading_selected", 0) <= flags.get("heading_frame", 0))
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
    need(
        flow["frame"]["records"] == size
        and sum(flow["ordered"].values()) == flow["frame"]["unambiguous"]
    )
    need(
        flow["frame"]["unambiguous"] + flow["frame"].get("ambiguous_aliases", 0)
        == flow["frame"]["projected"]
    )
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
