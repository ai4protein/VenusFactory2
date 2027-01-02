"""Check the complete metadata frame and release only the eligibility counts."""
from collections import Counter
from pathlib import Path

import identity
import receipts
import schema
import source as s
import split_check


SAMPLING = "82f75130b5fdce4b3063c213f0ee154326916362f721b0803de467db1e3571d2"
DESIGN = "fb6d525a781575b844248ff7d022757a857e4e547187894d8169d352e4c7beba"


def unique(pages, repeated):
    """Combine copies only for linkage. Members of repeated works cannot be retained."""
    seen = {}
    for field, name, rows in pages:
        for row in rows:
            key = row["work"], row["version"]
            fingerprint = (field, name, s.sha(s.encoded(row)))
            if key in seen:
                s.require(seen[key] == fingerprint, "incompatible or cross-page version")
                repeated[key] += 1
            else:
                seen[key] = fingerprint
                yield field, row


def pages(root):
    """Return version keys for the mechanical eligibility screen, without scoring any target."""
    s.check_directory(root)
    manifest = s.read(root/"complete.json")
    s.require(receipts.collect(root, SAMPLING) == manifest)
    s.require(s.sha((s.AREA/"PRIOR.md").read_bytes()) == DESIGN)
    s.require(len(manifest["periods"]) == 44)
    for section, expected in zip(manifest["periods"], s.periods(), strict=True):
        field, start, end = expected
        s.require(section["span"] == list(expected))
        n = 0
        for name, pin in section["pages"]:
            file = root/name
            s.require(file.parent == root)
            page = s.read(file, pin)["page"]
            s.require(page["cursor"] == n and page["total"] == section["count"])
            rows = page["rows"]
            s.require(all(start <= row["date"] <= end for row in rows))
            yield field, name, rows
            n += len(rows)
        s.require(n == section["count"])


def population(root):
    """Return one row per pair to build the cross-inventory alias query."""
    return unique(pages(root), Counter())


def frame(root):
    repeated = Counter()
    data, keys = identity.gather(unique(pages(root), repeated))
    return data, keys, repeated


def primary(records, keys, previous, repeated):
    works = {k for k, _ in repeated}
    keep, counts = identity.screen(records, keys, previous, works)
    s.require(keep.isdisjoint(works))
    counts.update(repeated_pairs=len(repeated), extra_rows=sum(repeated.values()),
                  repeated_works=len(works), unique_pairs=sum(len(v) for v in records.values()))
    table = schema.first_only(records, keep)
    roles, admission = schema.allocate(table)
    split_check.verify(table, roles, admission)
    public = dict(linkage=counts, allocation=admission, first_topic=Counter(
        row.field for row in table.values() if row.topic))
    private = dict(roles=roles, metadata={k: v.export() for k, v in table.items()})
    return private, public


def complete(directory, tables, *, save):
    s.check_directory(directory)
    root = directory/"pages"
    s.require(len(tables) == 24 and {"window", "matched"} <= tables.keys())
    s.require(all(isinstance(v, set) for v in tables.values()))
    s.require(sorted(tables) == s.read(s.AREA/"history.json")["all_sources"])
    papers, keys, repeated = frame(root)
    private, result = primary(papers, keys, tables, repeated)
    inputs = s.sha((root/"complete.json").read_bytes())
    code = {p.name: s.sha(p.read_bytes()) for p in
            (s.AREA/name for name in ("identity.py", "source.py", "receipts.py", "schema.py",
                                      "split_check.py", "screen.py", "PRIOR.md", "SAMPLING.md",
                                      "alias_bridge.py", "collection_audit.py", "history.json"))}
    data = dict(source=inputs, methods=code, split=s.sha(s.encoded(private)), **result)
    items = {"roster.local": private, "eligibility.json": data}
    for path, obj in items.items():
        output = directory/path
        if save:
            receipts.put(output, obj)
        s.require(s.encoded(s.read(output)) == s.encoded(obj))
    return data
