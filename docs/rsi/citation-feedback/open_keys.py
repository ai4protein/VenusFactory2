"""Verify public openings. Stage 1 does not accept a terminal key, even as extra metadata."""

import json
import re

from access_xml import inspect
from masked import members, plan, read
from series import LOGS
from transport import HERE, digest, lines, need, pack

OUTPUT = (HERE / "training.json", HERE / "observations.json", HERE / "terminal.json")


def hex64(v):
    return type(v) is str and re.fullmatch(r"[0-9a-f]{64}", v)


def selected(key, receipt, offsets):
    need(type(key) is dict and set(key) == {"nonce", "positions"} and hex64(key["nonce"]))
    need(digest(pack(key)) == receipt["seal"])
    pos = key["positions"]
    need(type(pos) is list and len(pos) == receipt["contexts"])
    need(all(type(x) is int and 0 <= x < receipt["candidates"] for x in pos))
    need(len(set(pos)) == len(pos))
    need(len(offsets) == len(set(offsets)) == 8)
    need(all(type(x) is int and 0 <= x < len(pos) for x in offsets))
    return tuple(pos[i] for i in offsets)


def record(j, slot, key):
    return [j, slot, json.loads(pack(key))]


def binding(stage):
    return dict(stage=stage, assignment=digest((HERE / "assignment.json").read_bytes()))


def packet(stage, roles, groups, receipts, fetch):
    """Pure projection. During observation export only B1 is released for a target's B paper."""
    need(type(stage) is int and stage in (0, 1, 2))
    rows = []
    for j, r in sorted(groups.items()):
        need(type(j) is int and r["group"] == j and len(r["papers"]) == 2)
        need(r["phase"] == int(stage > 0))
        need(roles[j] in (("support", "target") if stage else ("fit", "learn", "assess")))
        for side, (slot, offsets) in enumerate(r["papers"]):
            split = roles[j] == "target" and side == 1
            if stage == 2 and not split:
                continue
            receipt = receipts[slot]
            if stage == 1 and split:
                # Suppress positions, checksum preimage and nonce of this entire paper.
                part = fetch(slot, True)
                need(type(part) is list and len(part) == len(set(part)) == 4)
                need(all(type(x) is int and 0 <= x < receipt["candidates"] for x in part))
                rows.append(record(j, slot, part))
            else:
                key = fetch(slot, False)
                selected(key, receipt, offsets)
                rows.append(record(j, slot, key))
    return rows


def parts(stage):
    from masked import labels

    phase = int(stage > 0)
    return labels(plan()["groups"]), members(phase), inspect(lines(LOGS[phase]))[0]


def collect(stage, raw, design):
    """Local exporter. A sealed key must match its earlier commitment before any selection."""
    roles, groups, receipts = design
    indices = {slot: offsets for r in groups.values() for slot, offsets in r["papers"]}

    def fetch(slot, split):
        key = raw(slot)
        if split:
            pos = selected(key, receipts[slot], indices[slot])
            return list(pos[:4])
        return key

    return packet(stage, roles, groups, receipts, fetch)


def verify(stage, rows, design, earlier=None):
    roles, groups, receipts = design
    need(type(rows) is list)
    lookup = {slot: x for _, slot, x in rows}
    need(len(lookup) == len(rows))
    expected = packet(stage, roles, groups, receipts, lambda slot, split: lookup[slot])
    need(pack(expected) == pack(rows))
    if stage == 2:
        previous = verify(1, earlier, design)
    out = {}
    for j, r in sorted(groups.items()):
        seq = []
        for side, (slot, offsets) in enumerate(r["papers"]):
            if stage == 2 and slot not in lookup:
                pos = previous[j][side]
            elif stage == 1 and roles[j] == "target" and side == 1:
                pos = tuple(lookup[slot])
            else:
                pos = selected(lookup[slot], receipts[slot], offsets)
                if stage == 2:
                    need(pos[:4] == previous[j][side])
            seq.append(pos)
        out[j] = tuple(seq)
    return out


def public(stage):
    need(type(stage) is int and stage in (0, 1, 2))
    data = read(OUTPUT[stage])
    need(pack(data) == pack(dict(binding(stage), rows=data["rows"])))
    prev = None
    if stage == 2:
        public(1)
        prev = read(OUTPUT[1])["rows"]
    return verify(stage, data["rows"], parts(stage), prev)


def local(stage):
    """Return the exact public payload. Writing is the responsibility of the experiment lock."""
    from pairs import schedule
    from projection import files
    from screen import load

    records = schedule(load()).records

    def raw(slot):
        key = files(records[slot])[1]
        need(not key.is_symlink())
        return json.loads(key.read_bytes())

    design = parts(stage)
    rows = collect(stage, raw, design)
    if stage == 2:
        public(1)
    verify(stage, rows, design, read(OUTPUT[1])["rows"] if stage == 2 else None)
    return dict(binding(stage), rows=rows)
