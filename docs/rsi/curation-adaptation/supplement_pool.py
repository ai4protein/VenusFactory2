"""Check whether adding disjoint journals can meet all pre-existing quotas."""
from collections import Counter, defaultdict
from fractions import Fraction
import json
import sys

import additional_history as h
import additional_links as d
import index_inputs as i
import pairing as p

PARTS = ("development", "training")
FILL = (*p.LEARN, "same")
LOCK = i.HERE / "combined.lock"
REPORT = i.HERE / "combined.json"
FILES = ("ADDITIONAL.md", "supplement_pool.py", "test_supplement_pool.py", "additional.lock",
         "additional_history.py", "additional_links.py", "test_additional_history.py", *p.SOURCES)


def plan(key):
    consumed = json.loads(i.read(h.TABLE, key))
    incoming = i.read(h.LOCK, consumed["plan"])
    i.need(incoming == h.plan(json.loads(incoming)["procedure"]))
    earlier = json.loads(i.read(i.HERE / "capacity.json", h.PAIRED))
    i.need(i.read(p.LOCK, earlier["plan"]) == p.plan(h.EARLY))
    return i.pack(dict(history=key, records=consumed["roster"], earlier=h.EARLY, allocation=h.PAIRED,
                       order=FILL, minimum=p.MINIMUM, sources={s: i.sha(i.read(i.HERE / s)) for s in FILES}))


def select(role, groups, counts, k):
    g, n = p.MINIMUM[role]
    return (Fraction(int(groups[role] < g), g) +
            Fraction(min(max(0, n - counts[role]), k), n))


def assign(counts, fixed, episodes):
    i.need(set(fixed) <= set(counts))
    prior = defaultdict(set)
    n = Counter()
    for row in episodes:
        i.need(row["role"] in p.ROLES and row["venue"] not in counts)
        prior[row["role"]].add(row["venue"])
        n[row["role"]] += 1
    groups = Counter({k: len(v) for k, v in prior.items()})
    result = {}
    i.need(all(type(v) is int and 1 <= v <= p.MAX_PAIRS for v in counts.values()))
    order = sorted(counts, key=lambda v: (v not in fixed, -counts[v], p.key("allocate", v)))
    for venue in order:
        if venue in fixed:
            role = "same"
        else:
            size = counts[venue]
            best = max(FILL, key=lambda name: select(name, groups, n, size))
            if not select(best, groups, n, size):
                best = min(FILL, key=lambda name: Fraction(n[name], p.MINIMUM[name][1]))
            role = best
        result[venue] = role
        groups[role] += 1
        n[role] += counts[venue]
    return result


def form(rows, sizes, reserved, venues):
    reasons = {k: Counter() for k in PARTS}
    eligible = defaultdict(lambda: defaultdict(list))
    restricted = set()
    for row in rows:
        tag = p.identity(row)
        venue = venues[tag]
        name = row["origin"]
        i.need(row["group"] == d.NAME and name in PARTS)
        reasons[name]["retained"] += 1
        if venue in reserved:
            reasons[name]["overlapping"] += 1
            continue
        if name == "development":
            restricted.add(venue)
        ids = sizes[tag]
        if len(ids) < p.WIDTH:
            reasons[name]["short"] += 1
            continue
        i.need(len(ids) == len(set(ids)) == p.WIDTH)
        eligible[venue][name].append(tag)
    sets = {}
    for venue, entries in eligible.items():
        pairs = []
        for name in PARTS:
            terms = sorted(entries[name], key=lambda v: p.key("pair", v))
            count = min(p.MAX_PAIRS - len(pairs), len(terms) // 2)
            reasons[name]["unpaired"] += len(terms) % 2
            reasons[name]["cap"] += 2 * (len(terms) // 2 - count)
            reasons[name]["paired"] += 2 * count
            pairs.extend((terms[k], terms[k + 1]) for k in range(0, 2 * count, 2))
        if pairs:
            sets[venue] = pairs
    for parts in reasons.values():
        i.need(parts["retained"] == sum(parts[k] for k in ("overlapping", "short", "unpaired", "cap", "paired")))
    return sets, restricted & sets.keys(), {k: dict(x) for k, x in reasons.items()}


def positions(rows):
    chosen = {r["index"]: r for r in rows}
    i.need(len(chosen) == len(rows))
    samples = {}
    for k, (part, number, _, body) in enumerate(d.paragraphs()):
        if k in chosen:
            row = chosen[k]
            i.need(row["origin"] == part and row["numbers"] == [number])
            tag = p.identity(row)
            samples[tag] = p.positions(tag, p.occurrences([body]))
    i.need(len(samples) == len(rows))
    return samples


def paired(old, saved, current, selected):
    old_keys = {p.identity(x) for x in old}
    new_keys = {p.identity(x) for x in current}
    i.need(old_keys.isdisjoint(new_keys) and old_keys == set(saved["samples"]) and new_keys == set(selected))
    i.need(len(old_keys) == len(old) and len(new_keys) == len(current))
    union = [*old, *current]
    venues = p.components(union)
    taken = {venues[k] for k in old_keys}
    external = {venues[p.identity(x)] for x in old if x["group"] == "Genia"}
    mapping = {}
    held = defaultdict(set)
    episodes = []
    for row in saved["pairs"]:
        name = venues[row["support"]]
        i.need(venues[row["target"]] == name and mapping.setdefault(row["venue"], name) == name)
        held[name].add(row["role"])
        episodes.append(dict(row, venue=name))
    merged = sum(len(v) > 1 or (k in external and v != {"other"}) for k, v in held.items())
    over = sum(n > p.MAX_PAIRS for n in Counter(x["venue"] for x in episodes).values())
    if merged or over:
        return dict(eligible=False, conflicts=merged, excessive=over), None
    sets, fixed, losses = form(current, selected, taken, venues)
    roles = assign({k: len(v) for k, v in sets.items()}, fixed, episodes)
    added = Counter()
    for name in sorted(sets):
        for left, right in sets[name]:
            role = roles[name]
            i.need(name not in fixed or role == "same")
            episodes.append(dict(role=role, venue=name, support=left, target=right))
            added[role] += 1
    summary = p.audit(episodes, {p.identity(x): x["people"] for x in union})
    ok = all(z["enough"] for z in summary.values()) and all(added[role] for role in FILL)
    report = dict(eligible=ok, counts=losses, groups=summary, added={x: added[x] for x in p.ROLES},
                  constraints=len(fixed), original=len(saved["pairs"]), actual=len(episodes),
                  conflicts=merged, excessive=over)
    return report, dict(pairs=episodes, samples={**saved["samples"], **selected})


def run(args):
    private = i.home() / "combined_pairs.json"
    if len(args) == 2 and args[0] == "--plan":
        i.need(not REPORT.exists() and not private.exists())
        archive = plan(args[1])
        i.store(LOCK, archive, True)
        print("supplement", i.sha(archive))
        return
    i.need(len(args) == 2 and args[0] in ("--record", "--verify"))
    create = args[0] == "--record"
    if create:
        i.need(not REPORT.exists() and not private.exists())
    blob = i.read(LOCK, args[1])
    manifest = json.loads(blob)
    i.need(blob == plan(manifest["history"]))
    old, choice = h.original_data()
    incoming = json.loads(i.read(i.home() / "additional_roster.json", manifest["records"]))
    first = [r for r in old if r["reason"] == "retained"]
    second = [r for r in incoming if r["reason"] == "retained"]
    records, audit = p.classify(first, choice["samples"])
    i.need(records == choice["pairs"])
    i.need(audit == json.loads(i.read(i.HERE / "capacity.json", h.PAIRED))["counts"])
    status, result = paired(first, choice, second, positions(second))
    raw = i.pack(result)
    output = i.pack(dict(status, plan=args[1], roster=i.sha(raw)))
    i.store(private, raw, create)
    i.store(REPORT, output, create)
    print("counts", status.get("counts"), "added", status.get("added"))
    for name, row in status.get("groups", {}).items():
        print(name, row)
    print("conflicts", status["conflicts"], status["excessive"])
    print(args[0], "eligible", status["eligible"], i.sha(output), i.sha(raw))


if __name__ == "__main__":
    run(sys.argv[1:])
