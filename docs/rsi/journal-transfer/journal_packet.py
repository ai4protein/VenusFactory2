"""A typed handoff from offline evaluation to the separate local author process."""

import journal_cohort as study
from experience import context, shape
from transport import need, pack

FIRST, NEXT = study.FIRST, study.NEXT
DELIVERY = study.delivery
ROOT = study.ROOT


def packet(phase):
    need(phase in (FIRST, NEXT))
    return ROOT / (phase + "_packet.json")


def window(phase):
    need(phase in (FIRST, NEXT))
    return range(20, 404) if phase == FIRST else range(404, 500)


def sequence(value, size):
    need(type(value) in (tuple, list) and len(value) == size)
    return value


def panel(value):
    """Four groups of four reciprocal ranks for each of eight fixed rankers."""
    result = []
    for part in sequence(value, 4):
        methods = []
        for values in sequence(part, 8):
            col = tuple(sequence(values, 4))
            need(all(type(v) is int and 83333 <= v <= 1000000 for v in col))
            methods.append(col)
        result.append(tuple(methods))
    return tuple(result)


def report(template, value):
    if type(template) is dict:
        need(type(value) is dict and set(value) == set(template))
        return {k: report(template[k], value[k]) for k in template}
    if type(template) is list:
        return [report(t, v) for t, v in zip(template, sequence(value, len(template)), strict=True)]
    need(type(value) is int and abs(value) < 100000)
    return value


def history(phase, previous):
    if phase == FIRST:
        need(previous is None)
        return
    need(phase == NEXT and previous is not None)
    scores, entries = previous[:2]
    need(entries["accounting"]["advance"] is True)
    logs, snapshots = [], []
    slots = [p for batch in study.design.schedule(FIRST) for p in batch]
    for record, state, (block, arm, g) in zip(entries["logs"], scores, slots, strict=True):
        name = study.design.case(FIRST, block, arm, g)
        need(state["case"] == name == record["case"])
        need((record["block"], record["arm"], record["generation"]) == (block, arm, g))
        rule = record["proposal"]
        study.writers.program(rule)
        results = report(shape(), state["summary"])
        if arm == "absent":
            need(results == shape())
        snapshots.append(dict(case=name, summary=results))
        logs.append(dict(case=name, block=block, arm=arm, generation=g, proposal=rule))
    return [snapshots, dict(logs=logs, accounting=dict(advance=True))]


def encode(phase, table, previous=None):
    """No fit, reserved, unused or test positions, tokens, features or author names."""
    rows = [panel(table[j]) for j in window(phase)]
    return dict(version=1, phase=phase, rows=rows, before=history(phase, previous))


def unpack(phase, data):
    ids = window(phase)
    positions = {j: panel(value) for j, value in zip(ids, data["rows"], strict=True)}
    prior = history(phase, data["before"])
    need(pack(data) == pack(encode(phase, positions, prior)))
    groups = []
    for start in range(ids.start, ids.stop, 96):
        groups.append(
            dict(
                learn=[list(range(k, k + 4)) for k in range(start, start + 16, 4)],
                assess=list(range(start + 16, start + 96)),
            )
        )
    need(len(groups) == (4 if phase == FIRST else 1))
    return positions, {"waves": groups}, prior


def prepare(phase, data):
    scores, groups, prior = unpack(phase, data)
    return context(scores, groups), prior
