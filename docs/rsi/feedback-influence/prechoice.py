"""Record prospective one-step actions and check them with a separate credit evaluator."""
import sys

import intervention as model
import records as r

need = model.need
FORMAT = 1


def plan(source, transfer):
    fit = r.source_checks(source, transfer)
    ref = model.data.Reference(fit)
    original = r.load(r.A/"drafts.json")
    need(original["fixed"] == ref.export() == r.load(r.A/"teaching.lock")["reference"])
    drafts = model.tracks.programs(original)
    headings, _ = r.shards("support")
    citation = r.load(r.B/"questions_support.json")
    need(set(citation) == set(model.PANELS[1:]))
    banks = [model.data.Support(rows) for rows in [headings, *(citation[g] for g in model.PANELS[1:])]]
    need(tuple(b.n for b in banks) == model.HISTORIES and [b.pool for b in banks] == [12, 7, 7])
    return ref, drafts, banks


def actions(block, part, reference, offers, bank, evaluator):
    if part == 0:
        data = r.load(r.A/f"track_{block:02d}.json")
        indexed = model.tracks.decode(data, r.pin(r.A/"decisions.lock"), block, bank.n, bank.pool)
        checks = r.load(r.A/"verified.lock")["confirm"]["decisions"]
        need(r.sha256(model.tracks.bytes_of(indexed)).hexdigest() == checks[block])
        slots = [indexed]
    else:
        group = model.PANELS[part]
        data = r.load(r.B/f"route_{group}_{block:02d}.json")
        slots = model.method_order.decode(data, group, block, bank.n, r.pin(r.B/"policy.lock"))
    rows = list(model.histories(block, part, offers, reference, bank, slots, evaluator))
    need(len(rows) == model.enumerated(model.HISTORIES[part], part))
    return rows


def encode(block, tables):
    rows = [row for group in tables for row in group]
    need(all(len(row) == len(model.FIELDS) and all(type(v) is int for v in row) for row in rows))
    return r.pack(dict(version=FORMAT, block=block, fields=model.FIELDS, arms=model.ARMS,
                       views=model.VIEWS, panels=model.PANELS, rows=rows))


def confirm(key):
    obj = r.load(r.CHOICES, key)
    need(obj["version"] == FORMAT and obj["blocks"] == 12)
    need(obj["sources"] == r.keys(r.PREVIOUS) and obj["code"] == r.keys(r.LOGIC))
    need(obj["files"] == r.keys(r.SERIES, model.HERE))
    need(obj["original"] == r.pin(r.A/"verified.lock"))
    need(obj["transfer"] == r.pin(r.B/"routes_verified.lock"))
    return obj


def main(args):
    need(args and args[0] in ("--record", "--repeat", "--check"))
    create, replay = args[0] == "--record", args[0] == "--repeat"
    need(len(args) == (3 if create else 2))
    inputs = [*r.PREVIOUS, *r.LOGIC]
    if not create:
        inputs.extend([*r.SERIES, r.CHOICES])
    if not (create or replay):
        inputs.append(r.PROOF)
    if create or replay:
        need(not any(p.exists() for p in (*r.HELD, r.PROOF, r.RESULT)))
    outputs = [*r.SERIES, r.CHOICES] if create else [r.PROOF] if replay else []
    r.protect(inputs, outputs)
    if create:
        source, transfer = args[1:]
    else:
        info = confirm(args[1])
        source, transfer = info["original"], info["transfer"]
    code, files = r.keys(r.LOGIC), r.keys(r.PREVIOUS)
    reference, drafts, banks = plan(source, transfer)
    evaluator = model.direct if create else model.independent
    counts = []
    for block, path in enumerate(r.SERIES):
        tables = [actions(block, k, reference, drafts, bank, evaluator) for k, bank in enumerate(banks)]
        r.store(path, encode(block, tables), create)
        counts.append(list(map(len, tables)))
        print("writer", block, "opportunities by panel", counts[-1], flush=True)
    need(code == r.keys(r.LOGIC) and files == r.keys(r.PREVIOUS))
    need(all(row == [12348, 4440, 3552] for row in counts))
    record = dict(version=FORMAT, original=source, transfer=transfer, code=code, sources=files,
                  blocks=len(counts), counts=counts, files=r.keys(r.SERIES, model.HERE))
    r.store(r.CHOICES, r.pack(record), create)
    total = sum(map(sum, counts))
    need(total == 244080)
    if not create:
        r.store(r.PROOF, proof(args[1]), replay)
    print(args[0], total, "cases,", total*len(model.VIEWS), "views, sha256",
          r.pin(r.CHOICES if create else r.PROOF))


def proof(key):
    return r.pack(dict(choices=key, algorithm="integer-token-replay", states=2, views=5,
                       blocks=12, cases=244080, encoded=r.keys(r.SERIES, model.HERE)))


if __name__ == "__main__":
    main(sys.argv[1:])
