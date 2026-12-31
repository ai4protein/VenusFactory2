"""Full-size arithmetic test on artificial questions only. No service or source files."""
import csv
from hashlib import sha256
from io import StringIO
import json
import sys

import numpy.random  # noqa: F401  Load the artificial sample generator before disabling file reads.

import assessment as a
import intervention as m
import prechoice
import readback
import records as r
import results
from test_intervention import numeric, version, drafts

need = m.need


def programs(reference):
    copies = {}
    data = []
    for block in range(12):
        for label in m.ARMS:
            seed = list(drafts()[0, label])
            if block == 0:
                seed[0] = None
            if block == 1:
                seed = [None]*5
            if block == 2:
                seed = [m.p.INITIAL]*5
            if block == 3:
                seed[1] = seed[0]
            if block >= 4:
                seed[0] = version(rank=f"{block}a -6d", install=f"10g {block}m 1", restore="12g -7n",
                                  update=f"{block}e 70j -8l 50m 2mn")
            copies[block, label] = tuple(seed)
            data.append(dict(block=block, arm=label, offers=[z.export() if z else None for z in seed]))
    archive = dict(series=data, fixed=reference.export())
    need(m.tracks.programs(archive) == copies)
    return copies, readback.banks(archive)


def fake_observations():
    banks = [m.data.Support(numeric(700+g, n, 7 if g else 12)) for g, n in enumerate(m.HISTORIES)]
    panels = [numeric(900+g, n) for g, n in enumerate(m.JOURNALS)]
    for g, quotas in (
        (1, [4, 4, 4, 4, 2, 3, 4, 4, 4, 4, 1, 4, 2, 2, 4, 4, 1, 2, 2, 1]),
        (2, [4, 1, 4, 1, 4, 2, 4, 4, 3, 2, 4, 4, 4, 3, 4, 1]),
    ):
        for row, n in zip(panels[g], quotas, strict=True):
            row["held"] = row["held"][:n]
    need(sum(len(row["held"]) for g in panels[1:] for row in g) == 109)
    return banks, panels


def main():
    # All data stay in memory and no study file can be read after this point.
    sys.addaudithook(r.constrain([], []))
    print("Artificial data only. No inference or original requests.", flush=True)
    ref = m.data.Reference(numeric(876, 12))
    choices, (fixed, families) = programs(ref)
    banks, panels = fake_observations()
    control = readback.lookup([[row["held"] for row in panel] for panel in panels])
    points = a.reward_cache(panels)
    ledger = a.Ledger()
    sizes = []

    def processed():
        for b in range(12):
            output = []
            rules = [m.walk.programs(choices[b, arm]) for arm in m.ARMS]
            ranks = [tuple(rule.rank for rule in seq) for seq in rules]
            for g, bank in enumerate(banks):
                marks = ([m.tracks.generate(b, choices, ref, bank)] if g == 0
                         else m.method_order.runs(b, choices, ref, bank))
                rows = list(m.histories(b, g, choices, ref, bank, marks, m.direct))
                check = m.histories(b, g, choices, ref, bank, marks, m.independent)
                need(all(x == y for x, y in zip(rows, check, strict=True)))
                need(len(rows) == m.enumerated(bank.n, g))
                output.append(rows)
            content = prechoice.encode(b, output)
            need(0 < len(content) < 6_000_000)
            sizes.append(len(content))
            cases = json.loads(content)["rows"]
            for row in cases:
                x = a.Case(*row)
                active = x.draft == m.NATIVE
                ledger.include(b, x, ranks[x.arm] if active else ref.fixed,
                               rules[x.arm] if active else ref.fixed, points)
            print("simulated block", b, len(cases), "rows", flush=True)
            yield cases

    counts, identities = readback.compute(processed(), fixed, families, control)
    tables = dict(zip((*readback.NAMES, "means"), (*results.exact(ledger), results.means(ledger)), strict=True))
    need(all(0 < len(item) < 6_000_000 for item in tables.values()))

    def reread(name):
        return csv.DictReader(StringIO(tables[name].decode()))

    total = readback.verify_tables(counts, identities, reread)
    means = readback.verify_means(counts, reread)
    print("largest decision file", max(sizes), "largest export", max(map(len, tables.values())))
    print("checked", total, "count rows and", means, "means")
    need((total, means) == (22680, 336))
    saved = tables["overall"]
    trials = list(reread("overall"))
    trials[0]["gain"] = str(int(trials[0]["gain"]) + 1)
    tables["overall"] = results.table(tuple(trials[0]), (tuple(row.values()) for row in trials))
    try:
        readback.verify_tables(counts, identities, reread)
    except ValueError:
        print("altered count rejected")
    else:
        raise ValueError("undetected corruption")
    tables["overall"] = saved
    print("artificial table signature", sha256(b"".join(tables.values())).hexdigest())


if __name__ == "__main__":
    need(sys.argv[1:] == ["--artificial"])
    main()
