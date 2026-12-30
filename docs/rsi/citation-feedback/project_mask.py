"""Extract only the 16 selected matrices per journal. Requires the local feature mirror."""

import os

from access_xml import inspect
from check_series import audit
from masked import PLAN, assignment, chunks, dimensions, inputs, members, meta, plan, valid
from pairs import PHASES, schedule
from projection import read_design
from screen import load
from series import LOGS
from transport import digest, lines, need, write


def project(stage, roster, receipts):
    return [
        select(read_design(roster.records[i], receipts[i]), offsets) for i, offsets in stage["papers"]
    ]


def select(block, offsets):
    return [block["matrix"][offset] for offset in offsets]


def matrices(phase, roster):
    receipts = inspect(lines(LOGS[phase]))[0]
    counts = dimensions(phase)
    for j, stage in sorted(members(phase).items()):
        pair = project(stage, roster, receipts)
        valid(pair, counts[j])
        yield j, pair


def save(path, data):
    need(not path.is_symlink())
    if not path.exists():
        with path.open("xb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
    need(path.read_bytes() == data, "changed projection")


def emit():
    audit()
    roles = assignment(*map(members, (0, 1)))
    roster = schedule(load())
    checks = {}
    for p in (0, 1):
        parts = {}
        for f, data in chunks(p, matrices(p, roster)):
            save(PLAN.parent / f, data)
            parts[f] = digest(data)
        checks[PHASES[p]] = parts
    obj = meta(roles, checks)
    if not PLAN.exists():
        write(PLAN, obj)
    need(obj == plan())
    for p in (0, 1):
        print(PHASES[p], len(inputs(p)), "journals")
    print(
        "fit",
        len(roles["fit"]),
        "waves",
        [(sum(map(len, w["learn"])), len(w["assess"])) for w in roles["waves"]],
    )
    print("support", sum(map(len, roles["support"])), "target", len(roles["target"]))


if __name__ == "__main__":
    emit()
