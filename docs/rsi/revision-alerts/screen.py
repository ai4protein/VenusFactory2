"""Check the complete metadata frame and release only the eligibility counts."""
from collections import Counter
from pathlib import Path

import identity
import receipts
import schema
import source as s
import split_check


SAMPLING = "f125348fc5cfab81582c407c6db18fca004b17f059091e3cc48cce25e7e0b564"
DESIGN = "c46c863b0c745190c51cc78bb1e692f6de5ef8c901420174f224114aafd81145"


def population(root):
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
            for raw in page["rows"]:
                s.require(start <= raw["date"] <= end)
                yield field, raw
                n += 1
        s.require(n == section["count"])


def primary(records, keys, previous):
    keep, counts = identity.screen(records, keys, previous)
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
    s.require(len(tables) == 22 and all(isinstance(v, set) for v in tables.values()))
    papers, keys = identity.gather(population(root))
    private, result = primary(papers, keys, tables)
    inputs = s.sha((root/"complete.json").read_bytes())
    code = {p.name: s.sha(p.read_bytes()) for p in
            (s.AREA/name for name in ("identity.py", "source.py", "receipts.py", "schema.py",
                                      "split_check.py", "screen.py", "PRIOR.md", "SAMPLING.md"))}
    data = dict(source=inputs, methods=code, split=s.sha(s.encoded(private)), **result)
    items = {"roster.local": private, "eligibility.json": data}
    for path, obj in items.items():
        output = directory/path
        if save:
            receipts.put(output, obj)
        s.require(s.encoded(s.read(output)) == s.encoded(obj))
    return data
