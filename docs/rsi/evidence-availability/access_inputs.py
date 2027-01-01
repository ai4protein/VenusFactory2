"""Assign citation positions to separate numerical releases without generating identifiers."""
from collections import Counter

import access_opportunities as source
import access_forecast as f
import verify_forecasts as peer
from availability import need, order, pack

TASKS = ("supplements", "text")
OUTCOME = {"supplements": "hasSuppl", "text": "inEPMC", "fit_text": "inEPMC"}
FITTING = {"supplements": "fit", "text": "fit_text"}
DEVELOPMENT = (*source.ROLES, "fit_text")


def selected(assignment):
    need(set(assignment) == set(TASKS+DEVELOPMENT))
    index = {}
    for role, groups in assignment.items():
        for i, group in enumerate(groups):
            need(len(group["works"]) == 8)
            for j, key in enumerate(group["works"]):
                need(key not in index)
                index[key] = role, i, j
    return index


def extract(assignment, report, *, release, stream=source.pages.read_pages):
    """The support reader computes no flags for future positions. The terminal reader emits flags only."""
    need(release in ("support", "terminal"))
    lookup = selected(assignment)
    positions = {}
    future = release == "terminal"
    needed = {k for k, (role, i, j) in lookup.items() if role in TASKS or role == "fit_text" and not future}
    for _, item in stream(report):
        uid = order("entry", item["id"])
        if uid not in needed:
            continue
        role, number, j = lookup[uid]
        slot = (role, number, j)
        need(slot not in positions)
        label = None
        if role == "fit_text" or (j >= 4) == future:
            observed = item[OUTCOME[role]]
            need(observed in ("Y", "N"))
            label = int(observed == "Y")
        if future:
            positions[slot] = label
        else:
            positions[slot] = [source.encode(item), label]
    need(len(needed) == len(positions))
    collected = {}
    for role in (TASKS if future else (*TASKS, "fit_text")):
        out = []
        for i, group in enumerate(assignment[role]):
            slots = [positions[role, i, j] for j in range(8)]
            if future:
                need(slots[:4] == [None]*4)
                out.append(slots[4:])
            elif role == "fit_text":
                out.append(slots)
            else:
                x, truth = zip(*slots, strict=True)
                need(truth[4:] == (None,)*4)
                out.append(dict(x=list(x), known=list(truth[:4]), own=group["own"], previous=group["previous"]))
        collected[role] = out
    return collected


def flags(values):
    need(type(values) is list and len(values) == 4 and all(type(y) is int and y in (0, 1) for y in values))
    return tuple(values)


def features(v):
    need(type(v) is list and len(v) == 9)
    return f.Features(tuple(v[:8]), v[8])


def panel(record):
    need(type(record) is dict and set(record) == {"x", "known", "own", "previous"})
    need(type(record["own"]) is type(record["previous"]) is bool)
    need(type(record["x"]) is list and len(record["x"]) == 8)
    return tuple(map(features, record["x"])), flags(record["known"])


def confirm_groups(groups, inventory):
    need(set(groups) == set(TASKS))
    for role, entries in groups.items():
        need(len(entries) == inventory["sample"]["sizes"][role])
        stats = Counter()
        for record in entries:
            panel(record)
            stats["linked_to_own_support"] += record["own"]
            stats["linked_to_development"] += record["previous"]
            stats["no_match"] += not (record["own"] or record["previous"])
        need(dict(stats) == inventory["overlap"][role])


def controls(development, inventory):
    need(set(development) == set(DEVELOPMENT))
    references = {}
    for role in DEVELOPMENT:
        train = tuple(map(source.decode, development[role]))
        need(len(train) == inventory["sample"]["sizes"][role])
        for sample in development[role]:
            need(all(type(row) is list and len(row) == 2 for row in sample))
            for x, y in sample:
                features(x)
        if role in FITTING.values():
            y = [value for _, truth in train for value in truth]
            need(set(y) == {0, 1}, "cannot estimate a binary reference from one class")
            result = f.fit(train)
            peer.verify_fit(train, result)
            references[role] = result
    return {role: references[key] for role, key in FITTING.items()}


def assemble(assignment, inventory, collection, training):
    groups = extract(assignment, collection, release="support")
    development = dict(training, fit_text=groups.pop("fit_text"))
    confirm_groups(groups, inventory)
    fits = controls(development, inventory)
    profiles = {name: obj.describe() for name, obj in fits.items()}
    return pack(dict(development=development, tasks=groups, references=profiles))


def validate(value, inventory):
    need(set(value) == {"development", "tasks", "references"})
    confirm_groups(value["tasks"], inventory)
    fits = controls(value["development"], inventory)
    need(pack(value["references"]) == pack({k: ref.describe() for k, ref in fits.items()}))
    return fits


def targets(value, sample):
    need(set(value) == set(TASKS))
    for role, outcomes in value.items():
        need(len(outcomes) == len(sample["tasks"][role]))
        for row in outcomes:
            flags(row)
    return value
