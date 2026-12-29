"""Bounded acquisition with row-level mask commitments and separate public replay."""
from collections import Counter
from contextlib import contextmanager
import json
import sys

import complete_screen as selection
import handoff_reconcile as ids
import handoff_projection as projection
import handoff_slots as slots
from handoff_population import ROOT, PRIVATE, PRIOR
from access_xml import inspect, LIMIT
import open_data
from transport import digest, need, lines, pack, write

BATCH = 1600
LOCK = ROOT / "articles.lock"
OUTPUT = ROOT / "articles.json"
FILES = ("ARTICLES.md", "SUCCESSOR.md", "handoff_collect.py", "handoff_projection.py",
         "handoff_slots.py", "test_handoff_collect.py")
PRIOR_FILES = ("inventory.py", "legacy.py", "additional.py", "test_markup.py", "test_series.py",
               "series.py", "identity.py", "screen.py", "transport.py", "access_xml.py", "open_data.py",
               "markup.py", "projection.py", "similarity.py", "format_pilot.py", "pairs.py")


def sources():
    files = [*(ROOT / f for f in FILES), *(PRIOR / f for f in PRIOR_FILES),
             ids.EVENTS, ids.PAGES, selection.SUMMARY, selection.BINDING]
    need(not any(p.is_symlink() for p in files))
    return dict(screen=selection.seal(),
                files={p.relative_to(ROOT.parent).as_posix(): digest(p.read_bytes()) for p in files})


def ranges(n):
    for i in range(0, n, BATCH):
        yield ROOT / f"articles_{i // BATCH:02d}.jsonl", range(i, min(i + BATCH, n))


def plan():
    current = slots.build(selection.load())
    return current, dict(method=sources(), plan=current.public())


def freeze():
    need(not any(p.exists() for p in (LOCK, OUTPUT, projection.DESIGN, projection.SEALS)))
    need(not list(ROOT.glob("articles_*.jsonl")))
    roster, manifest = plan()
    write(LOCK, manifest)
    print("Frozen", len(roster.articles), "articles",
          Counter(p for p, _ in roster.groups.values()), digest(pack(manifest)))


def layout(manifest, minimum=(36, 128)):
    spec = manifest["plan"]
    groups = spec["groups"]
    order = []
    phases = []
    for i, (j, p, indices) in enumerate(groups):
        need(type(j) is int and j == i and type(p) is int and p in (0, 1))
        need(2 <= len(indices) <= slots.WIDTH and all(type(k) is int for k in indices))
        order.extend(indices)
        phases.append(p)
    need(phases == sorted(phases))
    need(all(minimum[p] <= phases.count(p) <= slots.LIMITS[p] for p in (0, 1)))
    need(order == list(range(len(order))))
    flagged = spec["metadata_only"]
    need(sorted(set(flagged)) == flagged)
    need(all(type(i) is int and 0 <= i < len(groups) for i in flagged))
    return len(order)


def public(manifest, minimum=(36, 128)):
    n = layout(manifest, minimum)
    ledger, done, counts = [], {}, {}
    need(set(ROOT.glob("articles_*.jsonl")) == {p for p, _ in ranges(n)})
    for path, section in ranges(n):
        rows = lines(path)
        finished, _, _, _ = inspect(rows)
        need(set(finished) == set(section))
        done.update(finished)
        ledger.extend(rows)
        counts[path.name] = digest(path.read_bytes())
    complete, _, _, _ = inspect(ledger)
    need(complete == done)
    requests = [done[k]["request"] for k in range(n)]
    need(len(set(requests)) == n and manifest["plan"]["requests"] == digest(pack(requests)))
    totals = Counter()
    for r in done.values():
        state = r.get("reason", "transport")
        totals[state] += 1
        if state in ("identities", "saved"):
            need(r["event"] == "complete" and 0 < r["size"] <= LIMIT)
            need(0 <= r["contexts"] <= r["candidates"] and 12 <= r["candidates"] <= 200)
            need(len(bytes.fromhex(r["projection"])) == 32)
            need((r["contexts"] >= projection.MINIMUM) == (state == "saved") == ("seal" in r))
            if state == "saved":
                need(len(bytes.fromhex(r["seal"])) == 32)
        else:
            need("projection" not in r and "seal" not in r)
    result = dict(manifest=digest(pack(manifest)), scheduled=n, ledger=counts, counts=totals,
                  attempts=Counter(e["event"] for e in ledger))
    return result, done


def private(done):
    folders = {projection.DESIGN: set(), projection.SEALS: set()}
    for i, r in done.items():
        if projection.identity_block(i, r) is not None:
            p, q = projection.paths(i)
            folders[p.parent].add(p.name)
            if r["reason"] == "saved":
                folders[q.parent].add(q.name)
    for folder, names in folders.items():
        need(folder.is_dir() and not folder.is_symlink())
        need({f.name for f in folder.iterdir()} == names)


@contextmanager
def single_instance():
    lock = PRIVATE / "articles-owner"
    need(not lock.is_symlink() and not PRIVATE.is_symlink())
    with lock.open("a+b") as file:
        file.seek(0)
        if sys.platform == "win32":
            import msvcrt
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def acquire(roster, manifest, fetch):
    for folder in (projection.DESIGN, projection.SEALS):
        need(not folder.is_symlink())
        folder.mkdir(exist_ok=True)
    index = roster.requests()
    need(digest(pack(list(index.values()))) == manifest["plan"]["requests"])
    for path, section in ranges(len(index)):
        need(pack(manifest) == LOCK.read_bytes() and manifest["method"] == sources())
        entries = {i: roster.articles[i] for i in section}
        projector = projection.Source(fetch)
        reader = open_data.CloudReader(path, entries, projector.project, request_fn=projector.fetch)
        # Check completed projections before issuing new requests.
        for i, receipt in reader.done.items():
            projection.identity_block(i, receipt)
        for i in section:
            if i not in reader.done:
                need(all(not p.exists() for p in projection.paths(i)), "uncommitted projection")
        reader.run(list(section))
        inspect(lines(path), {i: index[i] for i in section})
        print("shard", path.name, "completed", len(section), flush=True)


def run(key=None, verify_private=False):
    raw = LOCK.read_bytes()
    manifest = json.loads(raw)
    need(raw == pack(manifest) and not LOCK.is_symlink())
    need(manifest["method"] == sources())
    if key or verify_private:
        roster, expected = plan()
        need(raw == pack(expected) and layout(manifest) == len(roster.articles))
    if key:
        need(not OUTPUT.exists() and digest(raw) == key)
        with single_instance():
            acquire(roster, manifest, open_data.download)
    result, receipts = public(manifest)
    if key or verify_private:
        private(receipts)
    need(raw == LOCK.read_bytes() and manifest["method"] == sources())
    if key:
        write(OUTPUT, result)
    need(OUTPUT.read_bytes() == pack(result))
    print(result["scheduled"], result["counts"], result["attempts"])
    return receipts


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["--freeze"]:
        freeze()
    elif args in (["--public"], ["--private"]):
        run(verify_private=args == ["--private"])
    elif len(args) == 2 and args[0] == "--collect":
        run(args[1])
    else:
        raise SystemExit("Use --freeze, --public, --private or --collect with the committed digest")
