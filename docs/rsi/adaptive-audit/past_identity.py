"""Identify previous allocations without opening any answers or writer messages."""
from collections import Counter
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "journal-evaluation"))
import eval_strata as previous  # noqa: E402
from transport import digest, need, pack  # noqa: E402

historical = previous.a
src = historical.source
history = historical.h
old = historical.eligible.prior
PINS = (
    ("heading-link/panels.json", "2e3ae9796b5364c28a40d87b16b363a1378330b1d9e170a3d2b84874c2d85e9b"),
    ("linkage-scale/panels.json", "2224c5d2b22d3e354a4cf3b982ec5dcda2e71183f2e61b26ee07e1bd2e3fef0a"),
    ("journal-transfer/panels.json", "47994739443dbfdbd3aece19fa555636a8d51335fe6ffdee4dd59624d3e4d3c0"),
    ("journal-generalization/roster.json", "417f11e654c3ba2ba4d2a018307528610199ea8bae167c7745052fe51f091339"),
)
COUNTS = (12480, 19680, 15864, 6144)
SIGNATURES = (65369, 81275, 56789, 32039)
SLOT_OFFSET = (0, 2520000, 0, 0)
PAST = frozenset("allocation_"+str(n) for n in range(4))


def identity_only():
    previous.identity_only()
    secret = ROOT.parents[3] / "frozen-journals-external-positions"
    external = ROOT.parent / "journal-generalization"

    def guard(event, args):
        if event in {"socket.connect", "socket.getaddrinfo", "subprocess.Popen", "os.system"}:
            raise PermissionError("offline")
        if event != "open" or not isinstance(args[0], (str, bytes, os.PathLike)):
            return
        f = Path(os.path.abspath(os.fsdecode(args[0])))
        if (f.is_relative_to(external) and f.name != "roster.json") or f.is_relative_to(secret):
            raise PermissionError("past decisions and outcomes")
        if f.is_relative_to(ROOT.parents[3] / "literature-audit22"):
            if not f.relative_to(ROOT.parents[3] / "literature-audit22").parts[0] in ("calendar", "projection", "identity"):
                raise PermissionError("non-identity input")
        if f.is_relative_to(ROOT.parent) and "receipts" in f.parts:
            raise PermissionError("no client records")

    sys.addaudithook(guard)


def positions(rows, offset):
    occupied = set()
    for r in rows:
        need(len(r["panels"]) == 2)
        for side in r["panels"]:
            need(len(side) == 12)
            for local in side:
                need(type(local) is int and 0 <= local + offset < 7_470_000 and local >= 0)
                slot = local + offset
                need(slot not in occupied)
                occupied.add(slot)
    return occupied


def assigned():
    by_slot = {}
    for i, ((name, h), expected, offset) in enumerate(zip(PINS, COUNTS, SLOT_OFFSET, strict=True)):
        raw = src.plain(ROOT.parent / name).read_bytes()
        need(digest(raw) == h)
        root = json.loads(raw)
        rows = root.get("selected", root)["positions"]
        ids = positions(rows, offset)
        need(len(ids) == expected and ids.isdisjoint(by_slot))
        by_slot.update(dict.fromkeys(ids, i))
    need({i for i, role in by_slot.items() if role < 2} == src.selected())
    return by_slot


def earlier():
    need(src.seal() == "1093b0d8985a62e94dc4b4956020b94c2fea47931598fbd4a9939a5f8308153a")
    slots = assigned()
    book = src.identity_book()
    need(len(book) == 249 and sum(i["summary"]["records"] for i in book) == 7_470_000)
    known = history.all_prior()
    legacy = history.audit_index(known.journals)
    names = set()
    by_arm, row_count = Counter(), Counter()
    sources = {p["source"] for p in book}
    need(len(sources) == 249)
    for slot, row in src.stream(book):
        roles = ()
        if slot in slots:
            prior = slots[slot]
            authors = row[-1][1]
            need(authors and authors == sorted(set(authors)) and names.isdisjoint(authors))
            names.update(authors)
            by_arm[prior] += len(authors)
            row_count[prior] += 1
            roles = ("allocation_"+str(prior),)
        known.journals.add(row[5], roles)
    need(tuple(row_count[i] for i in range(4)) == COUNTS)
    need(tuple(by_arm[i] for i in range(4)) == SIGNATURES)
    need(len(names) == sum(SIGNATURES))
    summary = dict(parts=len(sources), records=sum(src.SIZES), assigned=list(COUNTS),
                   signatures=list(SIGNATURES), distinct=len(names), older_authors=len(known.authors),
                   earlier_inventory=known.details, index=legacy,
                   roster_files=dict(PINS), prior_frames=digest(pack(sorted(sources))))
    return book, known, names, summary


if __name__ == "__main__":
    need(sys.argv[1:] == ["--inspect"])
    identity_only()
    _, _, _, report = earlier()
    print("historical exclusions", report["assigned"], report["signatures"], report["distinct"])
    print("identity counts", digest(pack(report)))
