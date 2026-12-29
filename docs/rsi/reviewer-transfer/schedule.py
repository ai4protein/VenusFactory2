"""Allocate whole journals using counts and prior exposure alone."""
import sys

from projection import FLOW, SEAL, digest, hashed, load_roster, need, pack, save, test_batch


def roles(groups, seen):
    early, late = groups
    slots = [dict(fit=[], test=[], reserve=[]) for _ in groups]
    eligible = [[], []]
    owners = early.keys() | late.keys()
    for j in sorted(owners):
        a, b = len(early.get(j, ())), len(late.get(j, ()))
        need(max(a, b) > 0)
        if b >= 20:
            eligible[1].append(j)
        elif a >= 20:
            eligible[0].append(j)
        else:
            if not a or not b:
                i = int(bool(b))
            else:
                i = int(hashed("transfer-short/" + j), 16) % 2
            slots[i]["fit"].append(j)
    for slot, journals in zip(slots, eligible, strict=True):
        ordered = sorted(journals, key=lambda j: hashed("transfer-role/" + j))
        for exposed in (False, True):
            block = [j for j in ordered if (j in seen) == exposed]
            slot["test"].extend(block[::2])
            slot["reserve"].extend(block[1::2])
    all_roles = [j for slot in slots for names in slot.values() for j in names]
    need(len(all_roles) == len(owners) and set(all_roles) == owners)
    return slots


def project(write=False):
    if write:
        need(not FLOW.exists() and not SEAL.exists())
    data, groups, seen = load_roster()
    slots = roles(groups, seen)
    batches, facts = [], []
    for pairs, g, slot in zip(data, groups, slots, strict=True):
        batch, info = test_batch(pairs, g, seen, slot["test"], slot["fit"])
        reserve = slot["reserve"]
        info.update(reserved=len(reserve), reserved_seen=sum(j in seen for j in reserve))
        batches.append(batch)
        facts.append(info)
    out = dict(periods=facts, roles=digest(pack(slots)), seal=digest(pack(batches)))
    if write:
        save(SEAL, batches)
        save(FLOW, out)
    need(not FLOW.is_symlink() and not SEAL.is_symlink())
    need(SEAL.read_bytes() == pack(batches) and FLOW.read_bytes() == pack(out))
    print(FLOW.read_text("ascii"))


if __name__ == "__main__":
    need(sys.argv[1:] in (["--allocate"], ["--check"]))
    project(sys.argv[1] == "--allocate")
