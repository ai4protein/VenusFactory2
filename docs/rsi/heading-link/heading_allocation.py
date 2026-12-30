"""Verify public bounds and the protected allocation before any utility is evaluated."""

import json
import sys

import heading_history as h
import heading_roles as role
import heading_sample as source
import heading_screen as eligible
from transport import need, digest, pack, write

ROOT = source.b.ROOT
PLAN = ROOT / "identity.lock"
ROSTER = ROOT / "panels.json"
FILES = (
    "IDENTITY.md",
    "heading_roles.py",
    "heading_history.py",
    "heading_screen.py",
    "heading_allocation.py",
    "test_heading_allocation.py",
)


def basis():
    paths = [
        *(ROOT / f for f in FILES),
        source.LOCK,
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
    for n, flags in zip(counts, selected["historical_journals"], strict=True):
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
