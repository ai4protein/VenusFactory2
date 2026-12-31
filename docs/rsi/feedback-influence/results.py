"""Closes the scoring ledger. Recreates every summary from integer feedback contrasts."""
import csv
from fractions import Fraction as F
from io import StringIO
import sys

import assessment as a
import intervention as m
import prechoice
import records as r

need = m.need
KEYS = ("panel", "arm", "draft", "comparison")
SPLITS = {
    "overall": ("total", ()),
    "by_writer": ("writers", ("block",)),
    "by_turn": ("turns", ("turn",)),
    "previous_errors": ("errors", ("delayed", "held")),
    "actions": ("moves", ("comparison_action", "full_action")),
}
OUTPUTS = tuple(r.HERE/f"{name}.csv" for name in (*SPLITS, "means"))


def table(fields, rows):
    out = StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(fields)
    for row in rows:
        need(len(row) == len(fields) and all(v is not None for v in row))
        writer.writerow(row)
    return out.getvalue().encode("ascii")


def exact(ledger):
    ledger.audit()
    for name, (attr, columns) in SPLITS.items():
        counters = getattr(ledger, attr)
        extra = ("distinct_previous_offers",) if name == "overall" else ()

        def data():
            for key in sorted(counters):
                suffix = (len(ledger.available[key[:3]]),) if extra else ()
                yield (*key, a.UNIT[m.PANELS.index(key[0])], *counters[key], *suffix)

        yield table((*KEYS, *columns, "unit", *a.METRICS, *extra), data())


def paired(ledger, panels, key, writer=None):
    totals = []
    for group in panels:
        index = (group, *key)
        row = ledger.total[index]
        if writer is not None:
            row = [u-v for u, v in zip(row, ledger.writers[(*index, writer)], strict=True)]
        stats = dict(zip(a.METRICS, row, strict=True))
        n = stats["n"]
        scale = n*a.UNIT[m.PANELS.index(group)]
        totals.append(tuple(F(stats[k], scale if k.startswith("sum_") else n)
                            for k in ("sum_full", "sum_alternative", "switch", "gain", "loss")))
    result = [sum(col)/len(totals) for col in zip(*totals, strict=True)]
    return (*result, result[0] - result[1])


def means(ledger):
    fields = (*KEYS, "full", "alternative", "switch", "gain", "loss", "difference",
              "omit_min", "omit_max", "full_vs_g1", "alternative_vs_g1", "difference_vs_g1")
    rows = []
    panels = [(name, (name,)) for name in m.PANELS] + [("citation_mean", m.PANELS[1:])]
    for scope, members in panels:
        for arm, draft, treatment in sorted(set(k[1:] for k in ledger.total)):
            key = (arm, draft, treatment)
            values = paired(ledger, members, key)
            omissions = [paired(ledger, members, key, w)[-1] for w in range(12)]
            changes = ("", "", "")
            if draft != "active":
                ref = paired(ledger, members, (arm, "1", treatment))
                changes = tuple(values[k]-ref[k] for k in (0, 1, -1))
                need(changes[2] == changes[0] - changes[1])
            rows.append((scope, *key, *values, min(omissions), max(omissions), *changes))
    need(len(rows) == 4*3*7*4)
    return table(fields, rows)


def block_rows(block, path):
    obj = r.load(path)
    need(set(obj) == {"version", "block", "fields", "arms", "views", "panels", "rows"})
    need(obj["block"] == block and obj["version"] == prechoice.FORMAT)
    for field in ("fields", "arms", "views", "panels"):
        need(tuple(obj[field]) == getattr(m, field.upper()))
    need(len(obj["rows"]) == 20340)
    seen = set()
    for row in obj["rows"]:
        need(all(type(v) is int for v in row))
        x = a.Case(*row)
        need(x.panel in range(3) and x.arm in range(3) and x.turn in range(2, 6))
        need(x.draft in range(-1, 6) and x.support in range(m.HISTORIES[x.panel]))
        need(x.position in range(1 if x.draft < 0 else m.PLACES[x.panel]))
        need(x.authority in range(x.turn) if x.draft < 0 else x.authority == x.draft)
        need(x[:6] not in seen and all(-1 <= v <= 5 for v in (*x[8:11], *x[15:18])))
        need(all(0 <= v <= 12 for v in x[12:15]) and all(-1000 <= v <= 1000 for v in x[23:]))
        seen.add(x[:6])
        yield x


def recover(source, transfer):
    refs, offers, _ = prechoice.plan(r.pin(r.A/"verified.lock"), r.pin(r.B/"routes_verified.lock"))
    panels = a.check_inputs(source, transfer)
    values = a.reward_cache(panels)
    ledger = a.Ledger()
    for b, path in enumerate(r.SERIES):
        families = [m.walk.programs(offers[b, arm]) for arm in m.ARMS]
        ranks = [tuple(k.rank for k in family) for family in families]
        for x in block_rows(b, path):
            active = x.draft == m.NATIVE
            ledger.include(b, x, ranks[x.arm] if active else refs.fixed,
                           families[x.arm] if active else refs.fixed, values)
        print("scored", b, flush=True)
    return ledger


def main(args):
    need(args and args[0] in ("--score", "--check"))
    create = args[0] == "--score"
    need(len(args) == (4 if create else 2))
    dependencies = (*r.LOGIC, *r.PREVIOUS, *r.HELD, *r.SERIES, r.CHOICES, r.PROOF)
    targets = (*OUTPUTS, r.RESULT)
    r.protect(dependencies if create else (*dependencies, *targets), targets if create else ())
    if create:
        proof, source, transfer = args[1:]
    else:
        report = r.load(r.RESULT, args[1])
        proof, source, transfer = report["verified"], report["primary"], report["transfer"]
    inputs = r.keys(dependencies)
    key = r.load(r.PROOF, proof)["choices"]
    prechoice.confirm(key)
    need(r.blob(r.PROOF) == prechoice.proof(key))
    ledger = recover(source, transfer)
    checks = ledger.reconcile()
    for path, raw in zip(OUTPUTS, (*exact(ledger), means(ledger)), strict=True):
        r.store(path, raw, create)
    need(inputs == r.keys(dependencies))
    manifest = dict(verified=proof, primary=source, transfer=transfer, comparisons=checks,
                    files=r.keys(OUTPUTS, r.HERE), inputs=inputs, panels=m.PANELS,
                    writers=12, decisions=244080, views=m.VIEWS)
    r.store(r.RESULT, r.pack(manifest), create)
    print(args[0], checks, "sha256", r.pin(r.RESULT))


if __name__ == "__main__":
    main(sys.argv[1:])
