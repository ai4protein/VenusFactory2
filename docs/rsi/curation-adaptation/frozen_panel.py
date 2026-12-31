"""Release only the next role after verifying its predecessor.

This entry point reconstructs all public numerical author projections from
the locked teaching information before opening assessment observations.
"""
from collections import Counter
import json
import sys

import annotation as ann
import index_inputs as i
import history_book as h
from decision_trace import need
from panel_inference import Frame, PANELS
from sealed_routes import Block
from shortlists import Document, Marked, flags
from wave_summary import ARMS
from writing_schedule import decode

SOURCE = i.HERE / "features.lock"
ROUTES = i.HERE / "routes.lock"
REVIEW = i.HERE / "review.lock"
ENDPOINT = i.HERE / "target.lock"
FINAL = i.HERE / "results.lock"


def document(path, key=None):
    raw = i.read(path, key)
    item = json.loads(raw)
    need(i.pack(item) == raw)
    return item


def rows(path):
    raw = i.read(path)
    items = [json.loads(line) for line in raw.splitlines()]
    need(b"".join(map(i.pack, items)) == raw)
    return items


def series(result):
    table = {}
    for item in result["series"]:
        pair = item["block"], item["arm"]
        need(type(pair[0]) is int and pair[0] in range(12) and pair[1] in ARMS and pair not in table)
        need(len(item["offers"]) == 5)
        table[pair] = (h.w.p.INITIAL, *(decode(z) for z in item["offers"]))
    need(len(table) == 36)
    return tuple(Block(tuple(table[b, arm] for arm in ARMS)) for b in range(12))


def written(key):
    seal = document(h.ARCHIVE, key)
    plan = document(h.PLAN, seal["plan"])
    files = h.authorized()
    need({p.name: i.sha(i.read(p)) for p in h.PUBLIC} == seal["records"])
    baseline, waves = h.w.sources()
    state = h.w.Schedule(baseline, waves)
    need(h.plan(state, files) == plan)
    records, events = rows(h.PUBLIC[0]), rows(h.PUBLIC[1])
    need(len(events) == 104 and len(records) == 156)
    binary = document(h.PROBE)["executable"]
    for j in range(52):
        chunk = records[j * 3:j * 3 + 3]
        h.reconcile(state, *events[2 * j:2 * j + 2], chunk, seal["plan"], binary)
    need(i.pack(h.account(records)) == i.read(h.PUBLIC[3]))
    output = state.result()
    need(output == document(h.PUBLIC[2]))
    need(output["fit_hash"] == plan["fit"] and output["control_hashes"] == plan["controls"])
    return series(output), baseline, state.controls


def collection():
    return document(SOURCE, ann.FEATURES)


def groups():
    frame = document(i.home() / "word_shapes_groups.json", collection()["panels"]["groups"])
    need(len(frame) == 301)
    observed = Counter(row[0] for row in frame)
    need(observed == {**dict.fromkeys(h.w.ROLES, 15), "same": 108, "other": 118})
    split = {}
    journals = set()
    for name in (*h.w.ROLES, *PANELS):
        positions = tuple(j for j, row in enumerate(frame) if row[0] == name)
        venues = tuple(frame[j][1] for j in positions)
        need(journals.isdisjoint(venues))
        journals.update(venues)
        if name in PANELS:
            split[name] = (positions, Frame(name, venues, tuple(frame[j][3] for j in positions)))
    need(len(journals) == 161)
    return split


def holds():
    return tuple(sorted(j for positions, _ in groups().values() for j in positions))


def shape_table(role):
    need(role in ("observations", "endpoints"))
    current = collection()
    return document(ann.w.private(role), current["panels"][role])


def projection(role, predecessor):
    need(role in ("observations", "endpoints"))
    if role == "observations":
        written(predecessor)
    else:
        review = document(REVIEW, predecessor)
        need(review["identical"] is True and review["episodes"] == 2712 and review["verified"] == 2712)
        path = document(ROUTES, review["routes"])
        need(path["cases"] == 2712 and path["digests"] == review["checked_digests"])
        need(review["bounds"] == path["cases"] * 32)
        need(review["paths_per_case"] == path["selections"] == 189)
        for name, digest in path["public"].items():
            need(name in ("scope.json", "agreement.json", "submissions.json"))
            i.read(i.HERE / name, digest)
        need(len(path["public"]) == 3 and len(path["digests"]) == 12)
        for b, digest in enumerate(path["digests"]):
            i.read(i.home() / "sealed25" / f"writer-{b:02}.json", digest)
        source = document(h.SUPPORT, path["support"])
        i.read(label_path("observations"), source["sha256"])
        written(source["prior"])
    vector, counts = ann.numeric(role, collection())
    positions = holds()
    side = "support" if role == "observations" else "target"
    need(set(vector) == {str(j) for j in positions} and len(positions) == 226)
    need(all(set(obj) == {side} and len(obj[side]) == 80 for obj in vector.values()))
    need(counts == {"Genia": 118, "ProGene": 21, "DrugProt": 87})
    return vector, counts


def label_path(role):
    need(role in ("observations", "endpoints"))
    return i.home() / (role + "_labels.json")


def release(role, key, create):
    lock = h.SUPPORT if role == "observations" else ENDPOINT
    if create:
        h.client.a.clear((lock, label_path(role)))
        if role == "observations":
            h.client.a.clear((ROUTES, REVIEW, ENDPOINT, FINAL, label_path("endpoints")))
        else:
            h.client.a.clear((FINAL,))
        prior = key
    else:
        prior = document(lock, key)["prior"]
    values, counts = projection(role, prior)
    encoded = i.pack(values)
    seal = dict(role=role, prior=prior, features=ann.FEATURES, sha256=i.sha(encoded), counts=counts,
                articles=len(values), positions=80 * len(values))
    i.store(label_path(role), encoded, create)
    i.store(lock, i.pack(seal), create)
    print(role, counts, "commitment", i.sha(i.pack(seal)))


def support_inputs(key):
    hold = document(h.SUPPORT, key)
    need(hold["role"] == "observations" and hold["features"] == ann.FEATURES)
    blocks, fit, controls = written(hold["prior"])
    observed = shape_table("observations")
    target = shape_table("endpoints")
    checks = document(label_path("observations"), hold["sha256"])
    ids = holds()
    need(set(observed) == set(target) == set(checks) == {str(j) for j in ids})
    articles = {j: (Marked.load(observed[str(j)]["support"], checks[str(j)]["support"]),
                    Document.load(target[str(j)]["target"])) for j in ids}
    return blocks, fit, controls, articles, groups()


def targets(key):
    hold = document(ENDPOINT, key)
    review = document(REVIEW, hold["prior"])
    need(review["identical"] is True and review["verified"] == review["episodes"] == 2712)
    need(hold["role"] == "endpoints" and hold["features"] == ann.FEATURES)
    readings = document(label_path("endpoints"), hold["sha256"])
    return review["routes"], {j: flags(readings[str(j)]["target"]) for j in holds()}


def run(args):
    need(len(args) == 2 and h.client.a.hexadecimal(args[1]))
    modes = {"--release-support": ("observations", True), "--check-support": ("observations", False),
             "--release-target": ("endpoints", True), "--check-target": ("endpoints", False)}
    need(args[0] in modes)
    role, create = modes[args[0]]
    release(role, args[1], create)


if __name__ == "__main__":
    run(sys.argv[1:])
