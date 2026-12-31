"""Reproduce the prespecified sample and anonymous features without using labels.

Inputs and the numerical panels remain private. The public commitment names
the information roles and pins both the source and the anonymous projections.
"""
from collections import Counter
import json
import sys
import unicodedata

import additional_history as h
import additional_links as d
import index_inputs as i
import pairing as p
import supplement_pool as s

STUDY = "771fc8ec242f19ff463deff91b36b7dd31a32e5d504d553a703c4c4182e97923"
STATUS = "b557e0533d396f918cac1499427eb76f333d58038acc008e8590b2b18ecff28f"
WAVES = dict(zip(p.ROLES, (15, 15, 15, 15, 15, 108, 118), strict=True))
SPACES = ("teaching", "observations", "endpoints")
SEAL = i.HERE / "features.lock"
METHODS = ("STUDY.md", "word_shape.py", "test_word_shape.py", "combined.lock", "combined.json",
           "expanded.json", "additional.json")


def scale(a, b):
    i.need(type(a) is int and type(b) is int and 0 <= a <= b and b > 0)
    return (2000 * a + b) // (2 * b)


def flag(v):
    i.need(type(v) is bool)
    return 1000 * int(v)


def project(words, retained):
    i.need(len(retained) == len(set(retained)) and all(type(j) is int and 0 <= j < len(words) for j in retained))
    values = [w[3] for w in words]
    keys = [p.spelling(w) for w in values]
    counts = Counter(keys)
    marks = [any(c.isdigit() for c in w) or any(c.isupper() for c in w[1:]) for w in values]
    rows = []
    for n in retained:
        token = values[n]
        key = keys[n]
        length = len(token)
        upper = sum(c.isupper() for c in token)
        digits = sum(c.isdigit() for c in token)
        nearby = (n > 0 and marks[n - 1]) or (n + 1 < len(words) and marks[n + 1])
        row = [
            scale(min(length, 16), 16),
            scale(upper, length),
            flag(length > 1 and token[0].isupper() and all(c.islower() for c in token[1:])),
            flag(digits > 0),
            scale(digits, length),
            flag(upper > 0 and any(c.islower() for c in token)),
            flag(any(c.isupper() for c in token[1:])),
            scale(len(key) - len(set(key)), len(key)),
            scale(min(4, counts[key] - 1), 4),
            flag(not token.isascii()),
            flag(nearby),
            scale(n, max(1, len(words) - 1)),
        ]
        rows.append(row)
    return rows


def roster():
    i.read(i.HERE / "STUDY.md", STUDY)
    status = json.loads(i.read(s.REPORT, STATUS))
    i.need(status["eligible"] and status["actual"] == sum(WAVES.values()))
    summary = json.loads(i.read(s.LOCK, status["plan"]))
    i.need(s.plan(summary["history"]) == i.pack(summary))
    incoming = json.loads(i.read(i.home() / "additional_roster.json", summary["records"]))
    old, _ = h.original_data()
    batch = json.loads(i.read(i.home() / "combined_pairs.json", status["roster"]))
    episodes = batch["pairs"]
    i.need(Counter(e["role"] for e in episodes) == WAVES)
    wanted = {e[k] for e in episodes for k in ("support", "target")}
    i.need(len(wanted) == 2 * sum(WAVES.values()))
    people = {p.identity(r): r for r in old + incoming if r["reason"] == "retained" and p.identity(r) in wanted}
    i.need(people.keys() == wanted)
    i.need(p.audit(episodes, {k: r["people"] for k, r in people.items()}) == status["groups"])
    return batch, people


def bodies(records):
    primary = [r for r in records if r["group"] in p.GROUPS]
    yield from p.bodies(primary)
    remaining = {r["index"]: r for r in records if r["group"] == d.NAME}
    i.need(len(primary) + len(remaining) == len(records))
    for j, (part, number, _, text) in enumerate(d.paragraphs()):
        if j in remaining:
            row = remaining[j]
            i.need(row["numbers"] == [number] and row["origin"] == part)
            yield row, [text]


def routes(episodes):
    out = {k: {} for k in SPACES}
    for n, episode in enumerate(episodes):
        train = episode["role"] in p.LEARN
        for side in ("support", "target"):
            space = "teaching" if train else "observations" if side == "support" else "endpoints"
            addr = episode[side]
            i.need(addr not in out[space] and episode["role"] in WAVES)
            out[space][addr] = (n, side)
    all_ids = set().union(*(items.keys() for items in out.values()))
    i.need(len(all_ids) == len(episodes) * 2)
    return out


def reduce_venues(episodes, people):
    trained = {a for e in episodes if e["role"] in p.LEARN
               for side in ("support", "target") for a in people[e[side]]["people"]}
    venues = {}
    meta = []
    for e in episodes:
        left, right = [people[e[k]] for k in ("support", "target")]
        i.need(left["group"] == right["group"])
        venue = venues.setdefault(e["venue"], len(venues))
        cross = bool((set(left["people"]) | set(right["people"])) & trained)
        meta.append([e["role"], venue, left["group"], cross and e["role"] in p.HOLD])
    return meta


def features():
    batch, people = roster()
    episodes = batch["pairs"]
    spaces = routes(episodes)
    role = {addr: tag for tag, mapping in spaces.items() for addr in mapping}
    result = {k: {} for k in SPACES}
    for row, lines in bodies(list(people.values())):
        addr = p.identity(row)
        words = p.occurrences(lines)
        chosen = batch["samples"][addr]
        i.need(p.positions(addr, words) == chosen and len(chosen) == p.WIDTH)
        tag = role[addr]
        n, side = spaces[tag][addr]
        key = str(n)
        entry = result[tag].setdefault(key, {})
        i.need(side not in entry)
        entry[side] = project(words, chosen)
    for tag, mapping in spaces.items():
        i.need({(int(k), a) for k, v in result[tag].items() for a in v} == set(mapping.values()))
    result["groups"] = reduce_venues(episodes, people)
    return result


def private(name):
    i.need(name in SPACES + ("groups",))
    return i.home() / ("word_shapes_" + name + ".json")


def run(args):
    create = args == ["--record"]
    i.need(create or (len(args) == 2 and args[0] == "--check"))
    if create:
        i.need(not SEAL.exists() and all(not private(k).exists() for k in SPACES + ("groups",)))
    else:
        i.read(SEAL, args[1])
    material = features()
    sizes = {tag: len(records) for tag, records in material.items()}
    i.need(sizes == dict(teaching=75, observations=226, endpoints=226, groups=301))
    for tag, records in material.items():
        i.store(private(tag), i.pack(records), create)
    seal = i.pack(dict(inputs={k: i.sha(i.read(i.HERE / k)) for k in METHODS},
                       panels={tag: i.sha(i.pack(records)) for tag, records in material.items()},
                       sizes=sizes, python=sys.version.split()[0], unicode=unicodedata.unidata_version))
    i.store(SEAL, seal, create)
    print("shapes", sizes, i.sha(seal))


if __name__ == "__main__":
    run(sys.argv[1:])
