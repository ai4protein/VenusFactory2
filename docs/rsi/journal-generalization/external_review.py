"""Reconstruct the raw projection and every feature and position without evaluating a policy."""

import json
import re
from hashlib import sha256

import external_protocol as p

# isort: split
# The preceding module registers the frozen evaluators before import.
import external_sample as sample
from external_protocol import need, pack
from scale_review import reference

a = p.allocation.A


def raw_projection(ids):
    need(len(ids) == 6144)
    selected = {}
    start = 0
    for meta in a.source.identity_book():
        buf = a.source.projected_path(meta).read_bytes()
        need(sha256(buf).hexdigest() == meta["projection"])
        group = json.loads(buf)
        for slot in ids.intersection(range(start, start + len(group))):
            need(slot not in selected)
            record = group[slot - start][-1]
            selected[slot] = (record[2], record[3])
        start += len(group)
        del group, buf
    need(start == 7470000 and set(selected) == ids)
    return selected


def binding(method, item):
    def stamp(array):
        canonical = json.dumps(array, ensure_ascii=True, separators=(",", ":")) + "\n"
        return sha256(canonical.encode("ascii")).hexdigest()

    j, s, q, matrix, target, nonce = item
    return stamp(["journal-external-v1", method, j, s, q, stamp(matrix), target, nonce])


def verify(method, meta, roster, records, order, groups):
    need(set(meta) == {"method", "counts", "commitments"} and meta["method"] == method)
    need(set(groups) == set(meta["commitments"]) == {"visible", "terminal"})
    need(meta["counts"] == {"visible": 3168, "terminal": 928})
    need(len(order) == len(roster) == 256)
    pos = {"visible": 0, "terminal": 0}
    salts, bindings, index = set(), set(), set()
    features = 0
    for j, (lists, pairs) in enumerate(zip(roster, order, strict=True)):
        need(len(lists["panels"]) == len(pairs) == 2)
        for s, (ids, shuffled) in enumerate(zip(lists["panels"], pairs, strict=True)):
            need(len(ids) == 12 and pack(sorted(shuffled)) == pack(list(range(12))))
            titles = [records[ids[i]][0] for i in shuffled]
            query_ids = list(range(8)) if not s else [0, 1, 2, 3, 5, 6, 7, 8]
            for k, anchor in enumerate(query_ids):
                phase = "terminal" if j > 23 and s and anchor >= 5 else "visible"
                pointer = pos[phase]
                entry = groups[phase][pointer]
                need(pack(entry[:3]) == pack([j, s, k]) and len(entry) == 6)
                values, answer, nonce = entry[3:]
                need(type(answer) is int and 0 <= answer < 12 and shuffled[answer] == anchor)
                label = (j, s, answer)
                need(label not in index and re.fullmatch("[0-9a-f]{64}", nonce))
                check = binding(method, entry)
                need(nonce not in salts and check not in bindings)
                need(check == meta["commitments"][phase][pointer])
                expected = reference(titles, *records[ids[anchor]][1])
                need(pack(values) == pack(expected) and len(values) == 12)
                need(all(len(row) == 12 for row in values))
                features += sum(len(row) for row in values)
                salts.add(nonce)
                index.add(label)
                bindings.add(check)
                pos[phase] += 1
    for phase, n in pos.items():
        need(len(groups[phase]) == len(meta["commitments"][phase]) == n)
    need(pos == meta["counts"] and len(index) == len(salts) == len(bindings) == 4096)
    need(features == 589824)
    return {"rebuilt_queries": pos, "rebuilt_feature_values": features, "unique_commitments": len(bindings)}


def check(token, replay=False):
    meta = p.require(p.MASK, token)
    plan = p.authenticate(meta["method"])
    p.assert_clear([p.OBS, p.RELEASE, *p.shards("visible"), *p.shards("terminal")])
    allowed = [
        sample.KEYS,
        *sample.ENVELOPES.values(),
        p.allocation.PILOT,
        p.allocation.PANEL,
        p.HOME / "SAMPLE.md",
        p.MASK,
    ]
    if replay:
        allowed.append(p.REVIEW)
    p.prevent(allowed, [] if replay else [p.REVIEW], allow_source=True)
    data = p.allocation.construct()
    need(pack(data) == p.allocation.PANEL.read_bytes())
    roster = data["positions"]
    used = {i for entry in roster for side in entry["panels"] for i in side}
    records = raw_projection(used)
    keys = p.read(sample.KEYS)
    need(keys["method"] == plan and set(keys) == {"method", "orders"})
    groups = {}
    for phase, path in sample.ENVELOPES.items():
        body = p.read(path)
        need(set(body) == {"method", "phase", "rows"})
        need(body["method"] == plan and body["phase"] == phase)
        groups[phase] = body["rows"]
    facts = verify(plan, meta, roster, records, keys["orders"], groups)
    need(p.old.pin(p.MASK) == token)
    return p.write(p.REVIEW, dict(commitments=token, method=plan, **facts), replay)
