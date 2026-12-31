"""Pair articles after historical checks, without using any annotation values."""
from collections import Counter, defaultdict
import json
import re
import sys
import unicodedata

import expanded_inputs as a
import index_inputs as i

SEED = "separate-review-v1"
WIDTH = 80
MAX_PAIRS = 8
LEARN = ("fit", "wave1", "wave2", "wave3", "wave4")
HOLD = ("same", "other")
ROLES = LEARN + HOLD
GROUPS = ("Genia", "ProGene")
MINIMUM = {name: (6, 12) if name in LEARN else (24, 48) for name in ROLES}
SOURCES = ("PAIRS.md", "PAIRING.md", "pairing.py", "test_pairing.py", "expanded_inputs.py", "index_inputs.py")
FRAME = "fba4f364bba3a0e7d79b6b75bf67c3724a94e0d60ed0be424c3225817329407f"
LOCK = i.HERE / "pairing.lock"
REPORT = i.HERE / "capacity.json"


def key(*values):
    return i.sha(i.pack([SEED, *values]))


def spelling(text):
    return unicodedata.normalize("NFKC", text).casefold()


def occurrences(lines):
    return [(n, m.start(), m.end(), m.group()) for n, t in enumerate(lines)
            for m in re.finditer(r"[^\W_]+", t) if any(c.isalpha() for c in m.group())]


def distinct(words):
    seen = {}
    for z, (_, _, _, word) in enumerate(words):
        seen.setdefault(spelling(word), z)
    return list(seen.values())


def positions(article, words):
    selected = distinct(words)
    return sorted(selected, key=lambda w: key("positions", article, w))[:WIDTH]


def identity(row):
    i.need(len(row["numbers"]) == 1)
    return key("article", row["group"], i.accession(row["numbers"][0]))


def bodies(keep):
    required = {(r["group"], r["index"]): r for r in keep}
    i.need(len(required) == len(keep))
    for k, node in enumerate(a.genia()):
        addr = ("Genia", k)
        if addr not in required:
            continue
        r = required[addr]
        i.need(node.findtext("articleinfo/bibliomisc") == r["origin"])
        yield r, ["".join(s.itertext()) for s in node.findall("abstract/sentence")]
    with a.corpus() as archive:
        for k, (number, name, uri) in enumerate(a.progene_files(archive)):
            addr = ("ProGene", k)
            if addr not in required:
                continue
            r = required[addr]
            group, words, first = a.text_check(archive, name, uri)
            i.need(r["numbers"] == [number] and group == r["origin"] and words[:len(first)] == first)
            # The source token boundaries are retained. No annotation column is used.
            yield r, words[len(first):]


def components(rows):
    parent = {}

    def find(v):
        while parent[v] != v:
            parent[v] = parent[parent[v]]
            v = parent[v]
        return v

    for r in rows:
        ids = r["venues"]
        i.need(ids and len(ids) == len(set(ids)))
        for name in ids:
            parent.setdefault(name, name)
            left, right = sorted((find(name), find(ids[0])))
            parent[right] = left
    aliases = defaultdict(list)
    for name in parent:
        aliases[find(name)].append(name)
    encoded = {root: key("venue", sorted(keys)) for root, keys in aliases.items()}
    return {identity(r): encoded[find(r["venues"][0])] for r in rows}


def assign(counts):
    """Greedy balance in descending strata. Ties are specified in PAIRING.md."""
    total = Counter()
    groups = Counter()
    out = {}
    order = sorted(counts, key=lambda h: (-counts[h], key("allocate", h)))
    for h in order:
        i.need(type(counts[h]) is int and 1 <= counts[h] <= MAX_PAIRS)
        if (total["learn"], groups["learn"]) <= (total["same"], groups["same"]):
            part = min(LEARN, key=lambda name: (total[name], groups[name], LEARN.index(name)))
            total["learn"] += counts[h]
            groups["learn"] += 1
        else:
            part = "same"
        total[part] += counts[h]
        groups[part] += 1
        out[h] = part
    return out


def classify(keep, samples):
    venues = components(keep)
    i.need(len(venues) == len(keep) == len(samples) and set(venues) == set(samples))
    external = {venues[identity(r)] for r in keep if r["group"] == "Genia"}
    status = {name: Counter() for name in GROUPS}
    pool = defaultdict(list)
    for row in keep:
        group = row["group"]
        h = identity(row)
        geo = venues[h]
        status[group]["retained"] += 1
        if len(samples[h]) < WIDTH:
            status[group]["short"] += 1
        elif geo in external and group == "ProGene":
            status[group]["reserved"] += 1
        else:
            i.need(len(set(samples[h])) == len(samples[h]) == WIDTH)
            pool[geo].append(h)
    pairs = {}
    for venue, ids in pool.items():
        group = "Genia" if venue in external else "ProGene"
        items = sorted(ids, key=lambda v: key("pair", v))
        n = min(MAX_PAIRS, len(items) // 2)
        status[group]["unpaired"] += len(items) % 2
        status[group]["cap"] += len(items) - len(items) % 2 - 2 * n
        status[group]["paired"] += 2 * n
        if n:
            pairs[venue] = [items[2*t:2*t+2] for t in range(n)]
    for info in status.values():
        i.need(info["retained"] == sum(info[k] for k in ("short", "reserved", "unpaired", "cap", "paired")))
    roles = assign({k: len(v) for k, v in pairs.items() if k not in external})
    episodes = []
    for venue in sorted(pairs):
        role = "other" if venue in external else roles[venue]
        for left, right in pairs[venue]:
            episodes.append(dict(venue=venue, role=role, support=left, target=right))
    return episodes, {k: dict(counts) for k, counts in status.items()}


def audit(episodes, authors):
    in_use = set()
    by_venue = {}
    rows = {r: [] for r in ROLES}
    for e in episodes:
        group, role = e["venue"], e["role"]
        i.need(by_venue.setdefault(group, role) == role, "crossed journal")
        for addr in (e["support"], e["target"]):
            i.need(addr in authors and addr not in in_use, "article reuse")
            in_use.add(addr)
        rows[role].append(e)
    trained = {v for name in LEARN for e in rows[name] for k in ("support", "target") for v in authors[e[k]]}
    stats = {}
    for name, batch in rows.items():
        limit, threshold = MINIMUM[name]
        counts = Counter(e["venue"] for e in batch)
        i.need(max(counts.values(), default=0) <= MAX_PAIRS)
        overlap = no_names = mentions = 0
        for e in batch:
            x, y = (set(authors[e[k]]) for k in ("support", "target"))
            no_names += int(not x or not y)
            overlap += int(bool(x & y))
            mentions += int(bool((x | y) & trained))
        stats[name] = dict(components=len(counts), pairs=len(batch), articles=2*len(batch),
                           within_pair_author_hit=overlap, incomplete_author_keys=no_names,
                           hits_in_learning=mentions if name in HOLD else None,
                           enough=len(counts) >= limit and len(batch) >= threshold)
    return stats


def plan(digest):
    i.read(i.HERE / "PAIRS.md", FRAME)
    source = json.loads(i.read(i.HERE / "expanded.json", digest))
    return i.pack(dict(history=digest, roster=source["roster"], seed=SEED, width=WIDTH,
                       minimum=MINIMUM, maximum=MAX_PAIRS, unicode=unicodedata.unidata_version,
                       files={s: i.sha(i.read(i.HERE / s)) for s in SOURCES}))


def run(args):
    destination = i.home() / "pairs.json"
    if len(args) == 2 and args[0] == "--plan":
        i.need(not REPORT.exists() and not destination.exists())
        data = plan(args[1])
        i.store(LOCK, data, True)
        print("pair plan", i.sha(data))
        return
    i.need(len(args) == 2 and args[0] in ("--record", "--verify"))
    create = args[0] == "--record"
    if create:
        i.need(not REPORT.exists() and not destination.exists())
    frozen = i.read(LOCK, args[1])
    values = json.loads(frozen)
    i.need(frozen == plan(values["history"]))
    rows = json.loads(i.read(i.home() / "expanded_roster.json", values["roster"]))
    keep = [r for r in rows if r["reason"] == "retained"]
    samples = {identity(r): positions(identity(r), occurrences(lines)) for r, lines in bodies(keep)}
    episodes, counts = classify(keep, samples)
    stats = audit(episodes, {identity(r): r["people"] for r in keep})
    enough = all(x["enough"] for x in stats.values())
    choices = i.pack(dict(pairs=episodes, samples=samples))
    report = i.pack(dict(plan=args[1], roster=i.sha(choices), groups=stats, counts=counts, eligible=enough))
    i.store(destination, choices, create)
    i.store(REPORT, report, create)
    print("usage", counts)
    for name, detail in stats.items():
        print(name, detail)
    print("eligible", enough, "digest", i.sha(report), "private", i.sha(choices))


if __name__ == "__main__":
    run(sys.argv[1:])
