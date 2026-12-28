"""Freeze three program upgrades without any access to test outcomes."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys

from forecast import sources, loss, verified
from access import need, pack, sha
from seasons import pin
from audit_memory import audit
from agent.scientist.evidence_lab.upgrade_memory import initial

CONTROLS = ("cumulative", "recent", "point", "shifted")


def shift(groups):
    need(len(groups) == 12)
    rotated = json.loads(pack(groups))
    moved = Counter()
    for batch in range(3):
        strata = defaultdict(list)
        for i in range(4*batch, 4*batch+4):
            for j, row in enumerate(groups[i]["targets"]):
                strata[row[0]].append((i,j))
        for members in strata.values():
            for (i,j),(x,y) in zip(members, members[1:]+members[:1], strict=True):
                new = groups[x]["targets"][y]
                old = groups[i]["targets"][j]
                need(old[0] == new[0])
                rotated[i]["targets"][j][2:] = new[2:]
                moved["total"] += 1
                moved["different_source"] += int((i,j) != (x,y))
                moved["changed_outcome"] += int(old[2:] != new[2:])
    need(moved["total"] == 72)
    return rotated, dict(moved)


def decide(real, shifted, mode):
    need(mode in CONTROLS)
    state = initial()
    chosen = shifted if mode == "shifted" else real
    settings = "cumulative" if mode == "shifted" else mode
    result = []
    for g in range(1,4):
        rows = chosen[4*(g-1):4*g] if settings == "recent" else chosen[:4*g]
        options = [state.active, *state.stack[-2:-1], g]
        totals = [sum(r[j] for r in rows) for j in options]
        winner = options[totals.index(min(totals))]
        gains = [r[state.active]-r[winner] for r in rows]
        state = state.after(chosen[4*(g-1):4*g], mode=settings)
        result.append(dict(action=state.action, stack=list(state.stack), options=options,
                           totals=totals, winner=winner, margin=sum(gains)-max(gains)))
    need(result == audit(real, shifted, mode))
    return result


def develop(groups, tracks):
    fake, moved = shift(groups)
    def costs(data, programs):
        return tuple(tuple(loss(key, block, "entry") for key in programs)
                     for block in map(pack, data))
    decisions = []
    for (arm,i), (_,offers) in tracks.items():
        real, shuffled = costs(groups, offers), costs(fake, offers)
        actions = {kind:decide(real, shuffled, kind) for kind in CONTROLS}
        decisions.append(dict(arm=arm, line=i, actual=real, rotated=shuffled, policies=actions))
    return dict(rotation=moved, decisions=decisions)


def shape(data, tasks, n):
    need(set(data) == set(tasks) and len(data) == len(tasks))
    for groups in data.values():
        need(len(groups) == n)
        for group in groups:
            need(set(group) == {"support","targets"})
            need(len(group["support"]) == 4 and len(group["targets"]) == 6)
            for row in group["support"] + group["targets"]:
                need(type(row) is list and len(row) == 4 and
                     all(type(x) is int and 0 <= x <= 3 for x in row))


def load_development(folder, split_hash):
    split = json.loads(verified(folder/"split.lock", split_hash))
    flow = json.loads(verified(folder/"flow.json", split["flow"]))
    need(flow["pin"] == pin())
    info = flow["allocation"]
    need(info["tasks"] in (["title"], ["title","access"]))
    n = info["groups_per_task"]
    need(32 <= n <= 64 and info["outlets"] == n*10*len(info["tasks"]))
    dev = json.loads(verified(folder/"development.json", split["development"]))
    shape(dev, info["tasks"], 12)
    return split, info, dev


def prepare(folder, split_hash):
    _, _, dev = load_development(folder, split_hash)
    tracks = sources()
    return pack(dict(split=split_hash, learning={k:develop(groups,tracks) for k,groups in dev.items()}))


if __name__ == "__main__":
    folder = Path(sys.argv[1]).resolve()
    sealed = prepare(folder, sys.argv[2])
    with (folder/"decisions.lock").open("xb") as f:
        f.write(sealed)
    print("Decision lock", sha(sealed))
