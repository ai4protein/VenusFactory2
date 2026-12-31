"""Verify both rounds before opening any observation or target reference."""
from collections import Counter
from itertools import combinations
import json
import sys

from archive_client import HERE, document, need, pack, put, read, sha
import edit_design as plan
import message_sets as messages
import meter_reader as meters

TABLE = HERE / "assignments.json"
SLOTS = ("rank", "install", "restore", "update", "select", "probe")
BLOCKS = tuple(range(12))
PAIRS = tuple(combinations(plan.ARMS, 2))


def name(block, arm, edit):
    return f"rev27-{block:02}-{arm}-{edit}"


def restore(rows):
    """Translate the ledger without consulting the message generator."""
    expected = [item for stage in plan.STAGES for batch in plan.schedule(stage) for item in batch]
    need([r["case"] for r in rows] == expected)
    received = {}
    for row in rows:
        code, outcome = row["rule"], row["status"]
        need((code is not None) == (outcome == "valid"))
        need(code is None or set(code) == set(SLOTS))
        received[row["case"]] = code
    return [dict(block=b, arm=a, edits=[received[name(b, a, j)] for j in (1, 2)])
            for b in BLOCKS for a in plan.ARMS]


def difference(left, right):
    if left is None or right is None:
        return None
    return [k for k in SLOTS if left[k] != right[k]]


def audit(rows, texts, evidence, selection):
    """Do different locations correspond to different examples actually shown?"""
    need(len(texts) == len(evidence) == 216)
    submitted = {r["case"]: r["rule"] for r in rows}
    requests = {r["case"]: r["request"] for r in rows}
    need(len(submitted) == 216 and texts.keys() == submitted.keys() == evidence.keys())
    visible, rest, measures = {}, {}, []
    for b in BLOCKS:
        for a in plan.ARMS:
            for edit in (1, 2):
                case = name(b, a, edit)
                msg = texts[case]
                obj = json.loads(msg.splitlines()[-1])
                samples = obj.pop("examples")
                note = evidence[case]
                need(obj["edit"] == edit and len(samples) == 6)
                need(sha(msg.encode()) == requests[case] and sha(pack(samples)) == note["shown"])
                need(messages.match.describe(samples) == note["counts"])
                visible[case] = Counter(map(pack, samples))
                rest[case] = pack(obj)
                if edit == 1:
                    need(rest[case] == rest[name(b, "initial", 1)])
                    source = selection["selections"][b][a]
                    need(all(pack(source[key]) == pack(note[key]) for key in ("shown", "locations")))
                now = submitted[case]
                need(obj["current"] == ((submitted[name(b, a, 1)] if edit == 2 else None) or obj["original"]))
                measures.append(dict(block=b, arm=a, edit=edit, counts=note["counts"],
                                     types=len(visible[case]), changes=difference(obj["current"], now)))
    contrasts = []
    adjacent = {key: [] for key in ("paired2", "paired3", "paired4", "paired5")}
    gaps = {key: [] for key in ("shared", "displaced5", "withheld5", "initial", "regret")}
    for b in BLOCKS:
        for edit in (1, 2):
            for a, c in PAIRS:
                i, j = name(b, a, edit), name(b, c, edit)
                different = sum((visible[i] - visible[j]).values())
                need(0 <= different <= 6 and (different == 0 or requests[i] != requests[j]))
                contrasts.append(dict(block=b, edit=edit, left=a, right=c, examples=different,
                                      same_request=requests[i] == requests[j],
                                      same_other_fields=rest[i] == rest[j],
                                      outputs=difference(submitted[i], submitted[j])))
                if edit != 1:
                    continue
                if "paired5" in (a, c):
                    key = c if a == "paired5" else a
                    if key in gaps:
                        gaps[key].append(different)
                if c in adjacent and plan.ARMS.index(c) - plan.ARMS.index(a) == 1:
                    adjacent[c].append(different)
    need(len(contrasts) == 864 and len(measures) == 216)
    need(all(selection["gaps"][k]["different"] == x for k, x in gaps.items()))
    need(all(selection["adjacent"][k]["different"] == x for k, x in adjacent.items()))
    need(all(len(x) == 12 for x in (*gaps.values(), *adjacent.values())))
    return dict(details=measures, pairs=contrasts)


def account(key):
    later = document(HERE / "verified_two.lock", key)
    second, two = messages.verified_rows("two", key)
    first, one = messages.verified_rows("one", two["earlier"])
    earlier = document(HERE / "verified_one.lock", two["earlier"])
    need(one["signed"] == two["signed"] and one["earlier"] is None)
    for phase, expected in (("one", earlier), ("two", later)):
        need(pack(meters.examine(phase, expected["closed"])) == pack(expected))
    trial = plan.approved(one["signed"])
    selection = document(HERE / "comparisons.json", trial["selection"])
    return first + second, one, two, selection


def verified(key):
    rows, one, two, selection = account(key)
    inputs, receipts = {}, {}
    for phase, record in (("one", one), ("two", two)):
        own, _ = messages.name(phase)
        inputs.update(document(own, record["messages"]))
        receipts.update(record["evidence"])
    report = audit(rows, inputs, receipts, selection)
    assignments = restore(rows)
    state = messages.initialize(one["signed"])
    for i in range(0, 216, 3):
        state.accept(rows[i:i+3])
    other = state.release()
    need(pack(other["assignments"]) == pack(assignments) and inputs == state.messages)
    for entry in rows:
        k = entry["case"]
        need(pack(dict(receipts[k], request=entry["request"])) == pack(other["examples"][k]))
    return dict(verified=key, protocol=one["signed"], entries=assignments,
                possible=selection["persistence_possible"], source=sha(read(HERE / "assign_edits.py")), **report)


def run(args):
    need(len(args) == 2 and args[0] in ("--record", "--check"))
    new = args[0] == "--record"
    if new:
        need(not any(x.exists() for x in (TABLE, HERE / "support.lock", HERE / "target.lock")))
    report = verified(args[1])
    print("identical prompts among 432 pairs by round",
          [sum(r["same_request"] for r in report["pairs"] if r["edit"] == i) for i in (1, 2)])
    print("reconstructed", len(report["entries"]), put(TABLE, pack(report), new))


if __name__ == "__main__":
    run(sys.argv[1:])
