"""Authenticated source lists and identity-only imports for the journal transfer study."""

from collections import Counter
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
PRIOR = ROOT.parent / "linkage-scale"
PRIVATE = ROOT.parents[3] / "journal-transfer-input"
sys.path.insert(0, str(PRIOR))

import scale_sample as second  # noqa: E402
import scale_screen as screens  # noqa: E402
from scale_sample import b, first, projection  # noqa: E402
from transport import digest, need, pack, write  # noqa: E402

ORIGINS = (first, second)
SIZES = (2520000, 4950000)
NAMES = (65369, 81275)
WORKS = (12480, 19680)
ROSTERS = (
    "2e3ae9796b5364c28a40d87b16b363a1378330b1d9e170a3d2b84874c2d85e9b",
    "2224c5d2b22d3e354a4cf3b982ec5dcda2e71183f2e61b26ee07e1bd2e3fef0a",
)
STOPS = ("STOP.md", "interruption.json", "scale_interruption.py", "test_scale_interruption.py")
YEAR = 2001
LOCK = ROOT / "sample.lock"
SUMMARY = ROOT / "frame.json"


def protect(event, args):
    """Private metadata can be read for linkage, never earlier positions or author receipts."""
    second.protect(event, args)
    if event != "open" or not isinstance(args[0], (str, bytes, os.PathLike)):
        return
    p = Path(os.path.abspath(os.fsdecode(args[0])))
    if (
        (p.is_relative_to(second.PRIVATE) and not p.is_relative_to(second.DIRECTORY))
        or (
            p.parent == PRIOR
            and (
                p.name
                in (
                    "early.json",
                    "teacher.json",
                    "support.json",
                    "test.json",
                    "extra.json",
                    "unused.json",
                )
                or p.name.startswith("design_")
            )
        )
        or (
            p.is_relative_to(PRIOR.parents[3])
            and any(
                p.is_relative_to(PRIOR.parents[3] / ("linkage-scale-" + s + "-receipts"))
                for s in ("transfer", "successor")
            )
        )
    ):
        raise PermissionError("closed historical sample")


def plain(p):
    need(p.resolve() == p.absolute() and not p.is_symlink() and p.is_file())
    return p


def selected():
    occupied = set()
    start = 0
    for origin, size, count, names, key in zip(ORIGINS, SIZES, WORKS, NAMES, ROSTERS, strict=True):
        raw = plain(origin.SUMMARY.parent / "panels.json").read_bytes()
        need(digest(raw) == key)
        data = json.loads(raw)["selected"]
        slots = [i for row in data["positions"] for half in row["panels"] for i in half]
        need(data["ready"] is True and data["signatures"] == names)
        need(len(set(slots)) == len(slots) == data["selected_articles"] == count)
        need(all(type(i) is int and 0 <= i < size for i in slots))
        occupied.update(i + start for i in slots)
        start += size
    need(len(occupied) == sum(WORKS))
    return occupied


def preflight():
    need(ROOT.parent == b.ROOT.parent == second.ROOT.parent)
    need(second.OLD == b.ROOT and first is second.first)
    need(len(set((PRIVATE, b.PRIVATE, second.PRIVATE))) == 3)
    need((projection.FIRST, projection.BREAK, projection.LAST) == (1980, 2000, 2006))
    closed = plain(PRIOR / "interruption.json").read_bytes()
    need(digest(closed) == "44a1bd7a7dc5e8883993fc331c9c4f86128bd51f442dcfe8e6443f79602bffd6")
    obj = json.loads(closed)
    need(
        obj["authorized"] is False
        and obj["submitted_rules"] == 0
        and obj["later_disclosures"] == []
    )
    checks = [
        ROOT / n
        for n in ("SAMPLE.md", "journal_source.py", "test_journal_source.py", "feasibility.json")
    ]
    checks.extend(PRIOR / n for n in (*STOPS, "scale_screen.py"))
    checks.extend(
        o.SUMMARY.parent / n
        for o in ORIGINS
        for n in (
            "panels.json",
            "baseline.json",
            "baseline_requests.jsonl",
            "identity.lock",
            "sample.lock",
        )
    )
    return dict(
        years=[1980, YEAR, 2006],
        parts=[list(o.GRID) for o in ORIGINS],
        files={
            p.relative_to(ROOT.parent).as_posix(): digest(plain(p).read_bytes()) for p in checks
        },
        earlier_plans=[o.seal() for o in ORIGINS],
        excluded_articles=len(selected()),
    )


def seal():
    raw = plain(LOCK).read_bytes()
    need(pack(preflight()) == raw)
    return digest(raw)


def report():
    tables = [o.report() for o in ORIGINS]
    years = Counter()
    keys = set()
    attempts = Counter()
    for o, table, n in zip(ORIGINS, tables, SIZES, strict=True):
        need(table["records"] == n and pack(table) == plain(o.SUMMARY).read_bytes())
        years.update(table["years"])
        attempts.update(table["events"])
        keys.update(x["source"] for x in o.layout(o.LEDGER, o.DIRECTORY, True, False))
    need(len(keys) == len(set(first.GRID) | set(second.GRID)) == 249)
    need(sum(years.values()) == sum(t["flow"]["projected"] for t in tables))
    return dict(
        lock=seal(),
        files=len(keys),
        records=sum(SIZES),
        years=years,
        events=attempts,
        flow=dict(projected=sum(years.values())),
        sources=digest(pack(sorted(keys))),
        prior_panel_records=list(WORKS),
        prior_signatures=list(NAMES),
    )


def identity_book():
    need(pack(report()) == plain(SUMMARY).read_bytes())
    book = []
    for i, source in enumerate((screens.original, screens)):
        parts = source.identity_book()
        need(sum(p["summary"]["records"] for p in parts) == SIZES[i])
        book.extend(parts)
    need(len(book) == 249 and len({p["part"] for p in book}) == 249)
    return book


def projected_path(part):
    idx = part["part"]
    need((idx in first.GRID) != (idx in second.GRID))
    return plain(b.path((first if idx in first.GRID else second).DIRECTORY, idx))


def stream(book):
    slot = 0
    for page in book:
        raw = projected_path(page).read_bytes()
        need(digest(raw) == page["projection"])
        rows = json.loads(raw)
        need(len(rows) == page["summary"]["records"])
        for item in rows:
            yield slot, item
            slot += 1
        del rows, raw
    need(slot == sum(SIZES))


if __name__ == "__main__":
    sys.addaudithook(protect)
    sys.addaudithook(screens.history.verifier.pairing.protected)
    args = sys.argv[1:]
    need(args in (["--freeze"], ["--check"]))
    if args == ["--freeze"]:
        need(not any(p.exists() or p.is_symlink() for p in (LOCK, SUMMARY, PRIVATE)))
        write(LOCK, preflight())
        write(SUMMARY, report())
    expected = report()
    need(plain(SUMMARY).read_bytes() == pack(expected))
    print(
        "sample", seal(), expected["records"], expected["flow"]["projected"], digest(pack(expected))
    )
