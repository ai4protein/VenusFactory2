"""Bounded, logged study acquisition. No evaluation, role assignment or model calls."""

from collections import Counter
import os
from pathlib import Path
from contextlib import contextmanager
import json
import shutil
import sys

ROOT = Path(__file__).resolve().parent
OLD = ROOT.parent / "heading-link"
PRIVATE = ROOT.parents[3] / "linkage-scale-input"
sys.path.insert(0, str(OLD))

import baseline_parts as b  # noqa: E402
import heading_projection as projection  # noqa: E402
import heading_sample as first  # noqa: E402
from transport import digest, lines, need, pack, write  # noqa: E402

GRID = tuple(i for i in range(225, 556, 2) if i != 359)
LOCK = ROOT / "sample.lock"
LEDGER = ROOT / "baseline_requests.jsonl"
SUMMARY = ROOT / "baseline.json"
DIRECTORY = PRIVATE / "metadata"
LOCAL = ("SAMPLE.md", "scale_sample.py", "test_scale_sample.py")
PREVIOUS = (
    "STOP.md",
    "heading_stop.py",
    "capacity.json",
    "reconstruction.json",
    "baseline.json",
    "baseline_requests.jsonl",
    "sample.lock",
    "identity.lock",
    "panels.json",
)


def protect(event, args):
    """The old projection is only available for identity exclusion. Never read prior positions."""
    if event != "open" or not isinstance(args[0], (str, bytes, os.PathLike)):
        return
    p = Path(os.path.abspath(os.fsdecode(args[0])))
    if p.is_relative_to(b.PRIVATE / "blinding") or (
        p.parent == OLD and (p.name == "early.json" or p.name.startswith("design_"))
    ):
        raise PermissionError("prior answers and feature panels")


def historical_sources():
    summary = first.report()
    need(summary["records"] == 2520000 and first.SUMMARY.read_bytes() == pack(summary))
    history = first.layout(first.LEDGER, first.DIRECTORY, True, False)
    pilot = json.loads(b.CENSUS.read_bytes())["parts"]
    hashes = {row["source"] for row in [*history, *pilot]}
    need(len(hashes) == 87)
    return hashes


def preflight():
    need(len(GRID) == len(set(GRID)) == 165 and tuple(sorted(GRID)) == GRID)
    need(set(GRID).isdisjoint((*b.PILOT, *first.GRID)))
    need(b.ROOT == OLD and PRIVATE.parent == b.PRIVATE.parent and PRIVATE != b.PRIVATE)
    failed = (OLD / "capacity.json").read_bytes()
    need(digest(failed) == "212f79560b004b8a8c19cb8ba90c509b5d1c94885a1955de9967c0cfaba607ab")
    need(json.loads(failed)["qualified"] is False)
    paths = [*(ROOT / f for f in LOCAL), *(OLD / f for f in PREVIOUS)]
    need(all(p.resolve() == p.absolute() and p.is_file() for p in paths))
    return dict(
        parts=GRID,
        tree=projection.TREE,
        prior=first.seal(),
        excluded=digest(pack(sorted(historical_sources()))),
        dates=[projection.FIRST, projection.BREAK, projection.LAST],
        files={p.relative_to(ROOT.parent).as_posix(): digest(p.read_bytes()) for p in paths},
    )


def seal():
    raw = LOCK.read_bytes()
    need(not LOCK.is_symlink() and raw == pack(preflight()))
    return digest(raw)


def verify_item(row):
    p = b.path(DIRECTORY, row["part"])
    raw = p.read_bytes()
    need(digest(raw) == row["projection"])
    data = json.loads(raw)
    need(projection.projection_check(data, row["summary"]) == row["projection"])
    return data


def layout(log, directory, full, private):
    entries = first.layout(log, directory, full, private, GRID)
    need(historical_sources().isdisjoint(r["source"] for r in entries), "repeated baseline part")
    return entries


def report():
    pin = seal()
    entries = layout(LEDGER, DIRECTORY, True, False)
    counts, by_year = Counter(), Counter()
    for e in entries:
        summary = e["summary"]
        c, y = summary["flow"], summary["by_year"]
        need(sum(c.values()) == summary["records"] > 0 and sum(y.values()) == c.get("projected", 0))
        need(all(type(v) is int and v > 0 for v in [*c.values(), *y.values()]))
        need(all(projection.FIRST <= int(k) <= projection.LAST for k in y))
        need(all(len(e[k]) == 64 for k in ("source", "projection", "companion")))
        counts.update(c)
        by_year.update(y)
    totals = [
        sum(v for k, v in by_year.items() if int(int(k) >= projection.BREAK) == g) for g in (0, 1)
    ]
    need(sum(totals) == counts["projected"])
    return dict(
        lock=pin,
        ledger=digest(LEDGER.read_bytes()),
        files=len(entries),
        events=Counter(r["event"] for r in lines(LEDGER)),
        records=sum(counts.values()),
        eligible_before_overlap=totals,
        flow=counts,
        years=by_year,
    )


def freeze():
    need(not any(p.exists() or p.is_symlink() for p in (DIRECTORY, LOCK, LEDGER, SUMMARY)))
    b.pilot_run(private=True)
    need(projection.scope())
    need(not PRIVATE.exists() and not PRIVATE.is_symlink())
    PRIVATE.mkdir(mode=0o700)
    need(PRIVATE.resolve() == PRIVATE.absolute())
    write(LOCK, preflight())
    print("parts", len(GRID), "digest", seal())


@contextmanager
def owner():
    p = PRIVATE / "sample.owner"
    need(not p.is_symlink() and PRIVATE.resolve() == PRIVATE.absolute())
    with p.open("a+b") as fd:
        fd.seek(0)
        if sys.platform == "win32":
            import msvcrt

            msvcrt.locking(fd.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(fd.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def collect(token):
    need(token == seal() and not SUMMARY.exists() and not SUMMARY.is_symlink())
    b.pilot_run(private=True)
    branch = projection.scope()
    with owner():
        need(not SUMMARY.exists())
        DIRECTORY.mkdir(exist_ok=True)
        recorded = layout(LEDGER, DIRECTORY, False, True)
        for row in recorded:
            verify_item(row)
        connection = b.Reader(LEDGER)
        if recorded:
            b.time.sleep(1.1)
        forbidden = historical_sources() | {r["source"] for r in recorded}
        for step, index in enumerate(GRID[len(recorded) :], len(recorded) + 1):
            need(token == seal())
            need(shutil.disk_usage(DIRECTORY).free >= 2560 * 1024**2, "storage reserve")
            receipt = connection.read(
                index, DIRECTORY, lambda nodes: projection.extract(nodes, branch)
            )
            need(receipt["source"] not in forbidden, "reused file")
            forbidden.add(receipt["source"])
            verify_item(receipt)
            if step % 10 == 0:
                print("authenticated parts", step, flush=True)
        need(token == seal())
        layout(LEDGER, DIRECTORY, True, True)
        write(SUMMARY, report())


def verify(private=False):
    table = report()
    need(not SUMMARY.is_symlink() and pack(table) == SUMMARY.read_bytes())
    if private:
        for row in layout(LEDGER, DIRECTORY, True, True):
            verify_item(row)
    for key in ("files", "records", "events", "eligible_before_overlap", "flow"):
        print(key, table[key])
    return table


if __name__ == "__main__":
    sys.addaudithook(protect)
    args = sys.argv[1:]
    if args == ["--freeze"]:
        freeze()
    elif len(args) == 2 and args[0] == "--collect":
        collect(args[1])
        verify()
    elif args in (["--private"], ["--public"]):
        verify(args == ["--private"])
    else:
        raise SystemExit("Use --freeze, --collect with sample digest, --private or --public")
