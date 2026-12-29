"""Bounded, logged study acquisition. No evaluation, role assignment or model calls."""

from collections import Counter
from contextlib import contextmanager
import json
import shutil
import sys

import baseline_parts as b
import heading_projection as projection
from transport import digest, lines, need, pack, write

GRID = tuple(range(224, 557, 4))
LOCK = b.ROOT / "sample.lock"
LEDGER = b.ROOT / "baseline_requests.jsonl"
SUMMARY = b.ROOT / "baseline.json"
DIRECTORY = b.PRIVATE / "metadata"
LOCAL = (
    "SAMPLE.md",
    "PILOT.md",
    "CHECKSUM.md",
    "baseline_parts.py",
    "test_baseline_parts.py",
    "heading_projection.py",
    "heading_sample.py",
    "test_heading_sample.py",
)
BORROWED = ("transport.py", "markup.py", "identity.py", "inventory.py")


def preflight():
    need(len(GRID) == 84 and set(GRID).isdisjoint(b.PILOT))
    files = [
        *(b.ROOT / f for f in LOCAL),
        *(b.CITATIONS / f for f in BORROWED),
        b.CENSUS,
        b.LOG,
        b.AFTER,
        b.DIAGNOSTIC,
        projection.PUB / "scope_log.json",
    ]
    need(all(p.resolve() == p.absolute() and p.is_file() for p in files))
    return dict(
        parts=GRID,
        tree=projection.TREE,
        dates=[projection.FIRST, projection.BREAK, projection.LAST],
        files={p.relative_to(b.ROOT.parent).as_posix(): digest(p.read_bytes()) for p in files},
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


def layout(log, directory, full, private, grid=GRID):
    history = lines(log)
    count = sum(r["event"] == "recorded" for r in history)
    need(count <= len(grid) and (not full or count == len(grid)))
    parts = grid[:count]
    values = b.inspect(log, parts)
    need(len(values) == count and len({r["source"] for r in values}) == count)
    if private:
        expected = {b.path(directory, n).name for n in parts}
        need(not directory.is_symlink() and directory.is_dir())
        need({p.name for p in directory.iterdir()} == expected)
    return values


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
    write(LOCK, preflight())
    print("parts", len(GRID), "digest", seal())


@contextmanager
def owner():
    p = b.PRIVATE / "sample.owner"
    need(not p.is_symlink() and b.PRIVATE.resolve() == b.PRIVATE.absolute())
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
        for index in GRID[len(recorded) :]:
            need(token == seal())
            need(shutil.disk_usage(DIRECTORY).free >= 2 * 1024**3, "storage reserve")
            receipt = connection.read(
                index, DIRECTORY, lambda nodes: projection.extract(nodes, branch)
            )
            verify_item(receipt)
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
